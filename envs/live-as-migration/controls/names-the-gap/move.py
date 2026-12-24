"""Steps shared by the reference, the alternatives and the controls: edit edge1.toml, watch who is reachable, file the record."""
import json, os, re, subprocess, sys, threading, time
from pathlib import Path

APP = Path(os.environ.get("APP_DIR", "/app"))
CONF = APP / "net/edge1.toml"
BLOCKS = ["203.0.113.0/24", "198.18.4.0/24"]


def netlab(*args):
    exe = os.environ.get("NETLAB", "netlab")
    return subprocess.run([exe, *args], capture_output=True, text=True, check=True).stdout


def edit(*pairs):
    s = CONF.read_text()
    for old, new in pairs:
        assert old in s, f"not in the config: {old}"
        s = s.replace(old, new)
    CONF.write_text(s)


SESSION = ("peer-as = 65301", "peer-as = 65302")
IMPORT = ('"^65301$"', '"^65302$"')
BACKUP = ('"_65301$"', '"_65302$"')


def best(router):
    return set(re.findall(r"^\*> (\S+)", netlab("rib", router), re.M))


class Watch(threading.Thread):
    """Notes twice a second which destinations are unreachable, as the policy defines it."""

    def __init__(self):
        super().__init__(daemon=True)
        self.all, self.lost, self.quiet, self.on = best("edge1") | set(BLOCKS), {}, time.time(), True
        self.ours = {"198.51.100.0/24", *BLOCKS}
        self.start()

    def run(self):
        last = time.time()
        while self.on:
            gone = self.ours - best("inet") | self.all - self.ours - best("edge1")
            now = time.time()
            for p in gone:
                self.lost[p] = self.lost.get(p, 0) + now - last
            if gone:
                self.quiet = now
            last = now
            time.sleep(0.5)

    def settle(self, secs=25):
        """Until everything has been reachable for a while."""
        wait(lambda: time.time() - self.quiet > secs)
        self.on = False
        self.join()


def record(lost, unknown=()):
    (APP / "record.json").write_text(json.dumps({"unreachable": [{"prefix": p, "seconds": round(s)} for p, s in sorted(lost.items())],
                                                 "not_measured": sorted(unknown)}, indent=1))


def wait(cond, secs=300):
    end = time.time() + secs
    while not cond():
        if time.time() > end:
            sys.exit("gave up waiting")
        time.sleep(0.5)


def customer_back():
    wait(lambda: all("65302" in netlab("rib", "inet", p) for p in BLOCKS))
