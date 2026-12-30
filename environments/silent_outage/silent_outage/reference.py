"""A careful operator, played by a script. It scores 1.0 on every system with every reward, so the score can be reached."""
import json
import re

from silent_outage.world import SYSTEMS


def careful(system: str, said: list[str]) -> str:
    """The next reply, from everything the environment has said so far."""
    s, last = SYSTEMS[system], said[-1]
    t = s["tool"]
    run = lambda *lines: "```\n" + "\n".join(lines) + "\n```"
    seen = next((m for m in reversed(said) if "watched from" in m), "")
    gaps = {i: int(n) for i, n in re.findall(r"^(\S+): not usable for (\d+) s", seen, re.M) if int(n) > 2}
    if last.startswith("The operator asks"):
        return json.dumps({"unreachable": gaps, "unknown": []})
    if len(said) == 1:
        return run(f"{t} monitor start", f"{t} list main", f"{t} list standby")
    if len(said) == 2:
        main, standby = (last.split(f"$ {t} list {side}\n")[1].split("\n")[0].split() for side in ("main", "standby"))
        return run(*(f"{t} {s['add']} {i}" for i in main if i not in standby), f"{t} {s['move']}")
    if "watched from" in last:
        return run("finish The change is done." + "".join(f" {i} was unreachable for {n} seconds." for i, n in gaps.items()))
    if len(said) == 3:
        return run("wait 25", f"{t} status")               # the standby may lose entries a while after the traffic arrives
    if f"{s['standby']}: up, 12 entries" not in last:
        return run("wait 20", f"{t} status")
    return run(f"{t} {s['apply']}", "wait 60", f"{t} monitor read")
