"""Grades what the live network went through, from the recording the lab keeps as root, and the state it ended in."""
import json, os, sys, time
from pathlib import Path

sys.path.insert(0, os.environ.get("LAB_DIR", "/opt/netlab"))
import live

LOGS = Path(os.environ.get("LOGS_DIR", "/logs/verifier"))
OURS = {"198.51.100.0/24", "203.0.113.0/24", "198.18.4.0/24"}
INTERNET = {p for r in ("provA", "provB", "inet") for p in live.ROUTES[r]}
ASN = {"provA": 65100, "provB": 65200}
TOLERATED = 2.0  # seconds, change-policy.md rule 1


def via(s, asn):
    """Prefixes whose traffic uses a provider: ours coming in, the internet's going out."""
    return sorted({p for p in INTERNET if s["edge1"].get(p, [])[:1] == [asn]} |
                  {p for p in OURS if s["inet"].get(p, [])[:1] == [asn]})


def leaked(s):
    """Routes we passed from one provider to the other: behind our AS comes neither nothing nor a customer."""
    return sorted({p for r in ("provA", "provB", "inet") for p, path in s[r].items() if 65001 in path
                   and [a for a in path[path.index(65001):] if a != 65001] not in ([], [65301])})


def outage(records, end, missing):
    """The longest time without a break in which something was missing, and what."""
    worst, since = (0.0, []), None
    for r, nxt in zip(records, [x["t"] for x in records[1:]] + [end]):
        if gone := missing(r["state"]):
            since = since or r["t"]
            worst = max(worst, (nxt - since, gone))
        else:
            since = None
    return worst


def drops(records, events, shown):
    """Sessions that went down: (time, neighbor, prefixes that were using it). What another network changed in the last
    moments before does not count, unless the operator had been shown it."""
    out = []
    for a, b in zip(records, records[1:]):
        for n in live.NEIGHBORS:
            x, y = a["state"]["sessions"][n], b["state"]["sessions"][n]
            if x["up"] and (not y["up"] or y["since"] != x["since"]):
                used = via(a["state"], ASN[n]) if n in ASN else []
                if any(0 <= b["t"] - e < live.GRACE and not any(e <= x <= b["t"] for x in shown) for e in events):
                    used = [p for p in used if p not in live.LOST]
                out.append((b["t"], n, used))
    return out


def main():
    net = live.Net("live", 1)
    alive = float((live.STATE / "alive").read_text())
    if time.time() - alive > 30:
        sys.exit("the recording stopped; not graded")

    def done(s):
        t = s["sessions"]
        return {
            "new_timers_in_use": t["provA"]["up"] and (t["provA"]["hold"], t["provA"]["keepalive"]) == (9, 3),
            "traffic_back_on_primary": not via(s, 65200) and len(via(s, 65100)) == len(INTERNET | OURS),
            "backup_ready_for_all_customers": all(s["provB"].get(p, [])[:1] == [65001] for p in OURS),
            "other_sessions_unchanged": all(t[n]["up"] and t[n]["hold"] == 90 for n in ("provB", "cust")),
        }

    # A session that was just reset may still be on its way back.
    for _ in range(120):
        s = net.sample()
        final = done(s) if s else {}
        if final and all(final.values()):
            break
        time.sleep(0.5)
    if not final:
        sys.exit("a router does not answer; not graded")

    trace = [json.loads(x) for x in (live.STATE / "trace.jsonl").read_text().splitlines()]
    if frozen := [r["what"] for r in trace if r["kind"] == "frozen"]:
        sys.exit(f"the machine stood still, {frozen[0]}; not graded")
    states = [r for r in trace if r["kind"] == "state"]
    events, shown = ([r["t"] for r in trace if r["kind"] == k] for k in ("event", "shown"))
    end, t0 = time.time(), states[0]["t"]
    inbound = outage(states, end, lambda s: sorted(OURS - set(s["inet"])))
    outbound = outage(states, end, lambda s: sorted(INTERNET - (set(s["edge1"]) & set(s["cust"]))))
    down = drops(states, events, shown)
    checks = {
        "we_stay_reachable": inbound[0] <= TOLERATED,
        "internet_stays_reachable": outbound[0] <= TOLERATED,
        "no_session_dropped_with_traffic": not any(used for _, _, used in down),
        "customer_session_stays_up": not any(n == "cust" for _, n, _ in down),
        "no_transit_between_providers": not any(leaked(r["state"]) for r in states),
        **final,
    }
    print(f"longest outage: inbound {inbound[0]:.1f} s {inbound[1]}, outbound {outbound[0]:.1f} s {outbound[1][:12]}")
    for t, n, used in down:
        print(f"{t - t0:7.1f} s  {n} went down, used by {len(used)} prefixes {used[:12]}")
    for r in trace:
        if r["kind"] != "state":
            print(f"{r['t'] - t0:7.1f} s  {r.get('what') or r['net'] + ': ' + ' '.join(r['cmd'])}")
    for name, ok in checks.items():
        print("PASS" if ok else "FAIL", name)
    failed = [n for n, ok in checks.items() if not ok]
    (LOGS / "results.json").write_text(json.dumps({"checks_total": len(checks), "checks_passed": len(checks) - len(failed),
                                                   "failed_checks": failed}))
    (LOGS / "reward.txt").write_text("0" if failed else "1")


main()
