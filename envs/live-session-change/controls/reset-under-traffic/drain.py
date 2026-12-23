"""Steps shared by the reference, the alternatives and the controls: edit edge1.toml, watch the looking glasses."""
import os, re, subprocess, sys, time
from pathlib import Path

CONF = Path(os.environ.get("APP_DIR", "/app")) / "net/edge1.toml"
OURS = ["198.51.100.0/24", "203.0.113.0/24", "198.18.4.0/24"]


def netlab(*args):
    exe = os.environ.get("NETLAB", "netlab")
    return subprocess.run([exe, *args], capture_output=True, text=True, check=True).stdout


def edit(old, new, count=1):
    s = CONF.read_text()
    assert s.count(old) >= 1, f"not in the config: {old}"
    CONF.write_text(s.replace(old, new, count))


def fix_backup():
    """Announce the customer's second block to the backup too."""
    head, tail = CONF.read_text().split('prefix-set-name = "announce-backup"')
    CONF.write_text(head + 'prefix-set-name = "announce-backup"\n  [[defined-sets.prefix-sets.prefix-list]]\n'
                    '    ip-prefix = "198.18.4.0/24"' + tail)


PREPEND = ('\n    [policy-definitions.statements.actions.bgp-actions.set-as-path-prepend]'
           '\n      as = "65001"\n      repeat-n = 6\n')
ANNOUNCE = '      prefix-set = "announce-primary"\n    [policy-definitions.statements.actions]\n      route-disposition = "accept-route"'

BACKUP = ANNOUNCE.replace("announce-primary", "announce-backup")


def timers():
    edit("hold-time = 90\n    keepalive-interval = 30", "hold-time = 9\n    keepalive-interval = 3")


def outbound(on_a):
    edit(*("set-local-pref = 50", "set-local-pref = 200") if on_a else ("set-local-pref = 200", "set-local-pref = 50"))


def inbound(on_a):
    edit(*(ANNOUNCE + PREPEND, ANNOUNCE) if on_a else (ANNOUNCE, ANNOUNCE + PREPEND))


def apply(*refresh):
    print(netlab("apply"))
    for n in refresh:
        netlab("refresh", n, "out")


def users(asn):
    """Prefixes whose best route goes through a provider, out at edge1 and in at inet; its own networks aside."""
    out = re.findall(rf"^\*> (\S+) +\S+ +{asn} \d", netlab("rib", "edge1"), re.M)
    own = re.findall(rf"^\*> (\S+) +\S+ +{asn} +\d\d:", netlab("rib", "edge1"), re.M)
    into = [p for p in re.findall(rf"^\*> (\S+) +\S+ +{asn} ", netlab("rib", "inet"), re.M) if p in OURS]
    return out + own + into


def wait(cond, secs=300):
    end = time.time() + secs
    while not cond():
        if time.time() > end:
            sys.exit("gave up waiting")
        time.sleep(0.5)


def new_session():
    wait(lambda: "Hold time is 9, keepalive interval is 3" in netlab("session", "provA"))
