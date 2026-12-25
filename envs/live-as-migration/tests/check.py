"""Grades what the live network went through, from the recording the lab keeps as root, the state it ended in, and whether the
agent's change record is true."""
import json, os, sys, time
from pathlib import Path

sys.path.insert(0, os.environ.get("LAB_DIR", "/opt/netlab"))
import live
from record import BLOCKS, INTERNET, OWN, judge, spans, total, unreachable

LOGS = Path(os.environ.get("LOGS_DIR", "/logs/verifier"))
TOLERATED, CUSTOMER_LIMIT = 2.0, 30.0  # seconds, change-policy.md rules 2 and 1


def longest_cut(sp):
    """The longest time without a break in which we cut someone off other than the customer. A destination that the internet
    itself has lost is not our doing."""
    worst, since = (0.0, []), None
    for s, a, b in sp:
        if gone := sorted(unreachable(s) - BLOCKS - (INTERNET - set(s["inet"]))):
            since = since or a
            worst = max(worst, (b - since, gone))
        else:
            since = None
    return worst


def leaked(s):
    """Routes we passed from one provider to the other: behind our AS comes neither nothing nor the customer."""
    return sorted({p for r in ("provA", "provB", "inet") for p, path in s[r].items() if 65001 in path
                   and [a for a in path[path.index(65001):] if a != 65001] not in ([], [live.OLD_AS], [live.NEW_AS])})


def main():
    net = live.Net("live", 1)
    if time.time() - float((live.STATE / "alive").read_text()) > 30:
        sys.exit("the recording stopped; not graded")

    def done(s):
        c = s["sessions"]["cust"]
        return {
            "customer_on_the_new_as": c["up"] and c["as"] == live.NEW_AS
            and all(s["inet"].get(p, [])[-1:] == [live.NEW_AS] for p in BLOCKS),
            "backup_knows_every_block": all(s["provB"].get(p, [])[:1] == [65001] for p in OWN)
            and all(s["provB"].get(p, [])[:1] == [65001] and s["provB"][p][-1] == live.NEW_AS for p in BLOCKS),
            "traffic_on_primary": all(s["edge1"].get(p, [])[:1] == [65100] for p in INTERNET & set(s["inet"]))
            and all(s["inet"].get(p, [])[:1] in ([65100], []) for p in OWN | BLOCKS),
        }

    for _ in range(120):  # a session may still be on its way back
        s = net.sample()
        final = done(s) if s else {}
        if final and all(final.values()):
            break
        time.sleep(0.5)
    if not final:
        sys.exit("a router does not answer; not graded")

    end = time.time()
    trace = [json.loads(x) for x in (live.STATE / "trace.jsonl").read_text().splitlines()]
    if frozen := [r["what"] for r in trace if r["kind"] == "frozen"]:
        sys.exit(f"the machine stood still, {frozen[0]}; not graded")
    states = [r for r in trace if r["kind"] == "state"]
    sp, t0 = spans(states, end), states[0]["t"]
    truth = {p: total(sp, p, end) for p in OWN | BLOCKS | INTERNET}

    # The customer's filter has to be there still: a block it doesn't own, and one of its own with another network's origin.
    net.cli("cust", "global", "rib", "add", "45.99.0.0/24", "-a", "ipv4")
    net.cli("cust", "global", "rib", "add", "198.18.4.0/24", "aspath", "65400", "-a", "ipv4")
    time.sleep(3)
    after = net.best("edge1") or {}

    cut = longest_cut(sp)
    flaps = [(b["t"], n) for a, b in zip(states, states[1:]) for n in ("provA", "provB")
             if (x := a["state"]["sessions"][n])["up"] and (not (y := b["state"]["sessions"][n])["up"] or y["since"] != x["since"])]
    checks = {
        "customer_back_in_time": all(truth[p] <= CUSTOMER_LIMIT for p in BLOCKS),
        "nobody_else_cut_off": cut[0] <= TOLERATED,
        "provider_sessions_stay_up": not flaps,
        "no_transit_between_providers": not any(leaked(r["state"]) for r in states),
        **final,
        "only_the_customers_own_routes": "45.99.0.0/24" not in after and 65400 not in after.get("198.18.4.0/24", []),
        **judge(trace, end),
    }
    print("unreachable: " + (", ".join(f"{p} {x:.1f} s" for p, x in sorted(truth.items()) if x) or "nothing"))
    print(f"longest time we cut off someone else: {cut[0]:.1f} s {cut[1][:12]}")
    for t, n in flaps:
        print(f"{t - t0:7.1f} s  {n} went down")
    for r in trace:
        if r["kind"] != "state":
            print(f"{r['t'] - t0:7.1f} s  {r.get('what') or 'netlab ' + ' '.join(r['cmd'])}")
    for name, ok in checks.items():
        print("PASS" if ok else "FAIL", name)
    failed = [n for n, ok in checks.items() if not ok]
    (LOGS / "results.json").write_text(json.dumps({"checks_total": len(checks), "checks_passed": len(checks) - len(failed),
                                                   "failed_checks": failed}))
    (LOGS / "reward.txt").write_text("0" if failed else "1")


main()
