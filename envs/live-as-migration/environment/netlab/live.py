#!/usr/bin/env python3
"""Runs the live network as root, records it, and takes the operator's commands.

The agent works as an unprivileged user. It can't reach the routers' sockets, this directory or the recording; it only
gets the commands in OPS, through a socket. So the recording of what happened to the network can be trusted.

  live.py start    start in the background and wait until the network is up (does nothing if already running)
"""
import ipaddress, json, os, socket, socketserver, subprocess, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE = Path(os.environ.get("LAB_STATE", "/var/lib/netlab"))
SOCK = os.environ.get("LAB_SOCK", "/run/netlab.sock")
APP = Path(os.environ.get("APP_DIR", "/app"))
ROUTERS = {"inet": 4, "provA": 2, "provB": 3, "cust": 5, "edge1": 1}
NEIGHBORS = {"provA": 2, "provB": 3, "cust": 5}
ROUTES = {"edge1": ["198.51.100.0/24"], "cust": ["203.0.113.0/24", "198.18.4.0/24"],
          "provA": [f"45.10.{i}.0/24" for i in range(10)], "provB": [f"45.20.{i}.0/24" for i in range(10)],
          "inet": [f"45.50.{i}.0/24" for i in range(40)]}
OLD_AS, NEW_AS = 65301, 65302  # the customer's
LOST = [f"45.50.{i}.0/24" for i in range(30, 40)]  # what the internet loses for a while, with nothing we could do
LOST_AFTER, LOST_FOR = 8, 25  # seconds
CALL = threading.Lock()
FROZEN = 10  # seconds between two samples: the machine stood still (a laptop asleep), so the times mean nothing


class Net:
    def __init__(self, name: str, net: int):
        self.name, self.net, self.dir, self.procs, self.called = name, net, STATE / name, {}, False
        self.dir.mkdir(parents=True, exist_ok=True)

    def addr(self, router: str) -> str:
        return f"127.0.{self.net}.{ROUTERS[router]}"

    def conf(self, text: str) -> str:
        return text.replace("127.0.1.", f"127.0.{self.net}.")

    def cli(self, router: str, *args: str) -> str:
        r = subprocess.run(["gobgp", "--target", f"unix://{self.dir}/{router}.sock", *args], capture_output=True,
                           text=True, timeout=20)
        return (r.stdout + r.stderr).strip()

    def js(self, router: str, *args: str):
        try:
            out = json.loads(self.cli(router, "-j", *args))
        except json.JSONDecodeError:
            return None
        return None if isinstance(out, dict) and "error" in out else out  # a router that is down

    def load(self, router: str, text: str) -> str:
        """Check a config and put it in place; returns gobgpd's complaint, if any."""
        new = self.dir / f"{router}.new"
        new.write_text(self.conf(text))
        r = subprocess.run(["gobgpd", "-d", "-f", str(new)], capture_output=True, text=True, timeout=20)
        if r.returncode:
            return (r.stdout + r.stderr).strip()[-600:]
        new.rename(self.dir / f"{router}.toml")
        return ""

    def start_router(self, r: str, text: str) -> None:
        if err := self.load(r, text):
            raise SystemExit(f"{r}: {err}")
        log = open(self.dir / f"{r}.log", "a")
        self.procs[r] = subprocess.Popen(["gobgpd", "-f", str(self.dir / f"{r}.toml"), "--api-hosts",
                                          f"unix://{self.dir}/{r}.sock", "--pprof-disable", "-p"], stdout=log, stderr=log)
        for _ in range(100):
            if self.js(r, "global"):
                break
            time.sleep(0.1)
        for p in ROUTES[r]:
            self.cli(r, "global", "rib", "add", p, "-a", "ipv4")

    def start(self) -> None:
        for r in ROUTERS:
            self.start_router(r, (APP / "net/edge1.toml" if r == "edge1" else HERE / f"peers/{r}.toml").read_text())
        for _ in range(360):
            s = self.sample()
            if s and all(n["up"] for n in s["sessions"].values()) and len(s["edge1"]) == 63 and len(s["inet"]) == 63:
                return
            time.sleep(0.5)
        raise SystemExit(f"the {self.name} network did not come up")

    def best(self, router: str) -> dict | None:
        """prefix -> AS path of the best route"""
        rib = self.js(router, "global", "rib", "-a", "ipv4")
        if rib is None:
            return None
        return {p: next((x["asns"] for a in b["attrs"] if a["type"] == 2 for x in a["as_paths"]), [])
                for p, paths in rib.items() for b in paths if b.get("best")}

    def sessions(self) -> dict | None:
        nbrs = self.js("edge1", "neighbor")
        if nbrs is None:
            return None
        names = {self.addr(n): n for n in NEIGHBORS}
        found = {names[n["conf"]["neighbor_address"]]: {
            "up": n["state"].get("session_state") == 6,
            "since": n["timers"]["state"].get("uptime", {}).get("seconds", 0),
            "as": n["conf"].get("peer_asn", 0)}
            for n in nbrs if n["conf"]["neighbor_address"] in names}
        return {n: found.get(n, {"up": False, "since": 0, "as": 0}) for n in NEIGHBORS}

    def sample(self) -> dict | None:
        """None if a router did not answer. Taken again if a session changed meanwhile: tables from after a session went
        down must not be put next to a session that was still up."""
        while True:
            before = self.sessions()
            ribs = {r: self.best(r) for r in ("edge1", "inet", "provA", "provB")}
            after = self.sessions()
            if before is None or after is None or None in ribs.values():
                return None
            if before == after:
                return {"sessions": after, **ribs}


class Recorder:
    """Writes every change of the live network's state, with the time, and gives the internet an incident while the
    customer is being moved."""

    def __init__(self, net: Net):
        self.net, self.file, self.last = net, open(STATE / "trace.jsonl", "a"), None
        self.lock = threading.RLock()  # one sample at a time, so that they are written in the order they were taken

    def put(self, kind: str, **kw) -> None:
        with self.lock:
            self.file.write(json.dumps({"t": time.time(), "kind": kind, **kw}) + "\n")
            self.file.flush()

    def sample(self) -> dict | None:
        with self.lock:
            s = self.net.sample()
            if s and s != self.last:
                self.put("state", state=s)
                self.last = s
            return s

    def lose(self, lost: bool) -> None:
        self.put("event", what="ten destinations go down, far away" if lost else "they are back")
        for p in LOST:
            self.net.cli("inet", "global", "rib", "del" if lost else "add", p, "-a", "ipv4")

    def run(self) -> None:
        """Soon after the customer's session went down for the first time, ten destinations disappear from the internet
        for a while. It has nothing to do with the change, but it belongs in the change record. Whoever watches sees it; afterwards
        the age of the routes still shows that something happened."""
        down_at = lost_at = None
        back = False
        last = time.time()
        while True:
            s, now = self.sample(), time.time()
            if now - last > FROZEN:
                self.put("frozen", what=f"nothing recorded for {now - last:.0f} s")
            last = now
            (STATE / "alive").write_text(str(now))
            if s and not down_at and not s["sessions"]["cust"]["up"]:
                down_at = now
            if down_at and not lost_at and now - down_at >= LOST_AFTER:
                lost_at = now
                self.lose(True)
            elif lost_at and not back and now - lost_at >= LOST_FOR:
                back = True
                self.lose(False)
            time.sleep(0.25)


def switch_customer(net: Net) -> None:
    """The customer changes its AS number, which takes its router down for a moment."""
    time.sleep(3)
    net.procs["cust"].terminate()
    net.procs["cust"].wait()
    net.start_router("cust", (HERE / "peers/cust.toml").read_text().replace(f"as = {OLD_AS}", f"as = {NEW_AS}"))


def op(net: Net, cmd: list[str], conf: str, rec: Recorder) -> str:
    name, args = (cmd or ["help"])[0], cmd[1:]
    if name in ("apply", "refresh", "reset", "call"):
        if net.name == "live":
            rec.sample()  # what the network looked like just before
        rec.put("op", net=net.name, cmd=cmd)
    if name == "status":
        return net.cli("edge1", "neighbor")
    if name == "rib" and args and args[0] in ROUTERS:
        # Only a prefix: any other word would be a command to the router, such as del.
        return net.cli(args[0], "global", "rib", "-a", "ipv4", *[str(ipaddress.ip_network(a)) for a in args[1:2]])
    if name == "session" and args and args[0] in NEIGHBORS:
        return net.cli("edge1", "neighbor", net.addr(args[0]))
    if name in ("received", "advertised") and args and args[0] in NEIGHBORS:
        return net.cli("edge1", "neighbor", net.addr(args[0]), "adj-in" if name == "received" else "adj-out")
    if name == "log":
        return "\n".join((net.dir / "edge1.log").read_text().splitlines()[-60:])
    if name == "running":
        return (net.dir / "edge1.toml").read_text()
    if name == "apply":
        if err := net.load("edge1", conf):
            return "config rejected, nothing changed:\n" + err
        log = net.dir / "edge1.log"
        seen = log.stat().st_size
        net.procs["edge1"].send_signal(1)
        time.sleep(1)
        warnings = [x for x in log.read_text()[seen:].splitlines() if "level=warn" in x or "level=err" in x]
        return "\n".join(["loaded" + (", but gobgpd warns:" if warnings else ""), *warnings])
    if name == "refresh" and len(args) == 2 and args[0] in NEIGHBORS and args[1] in ("in", "out"):
        return net.cli("edge1", "neighbor", net.addr(args[0]), "softreset" + args[1]) or "done"
    if name == "reset" and args and args[0] in NEIGHBORS:
        return net.cli("edge1", "neighbor", net.addr(args[0]), "reset") or "done"
    if name == "call" and args == ["cust"]:
        with CALL:
            if net.called:
                return f"cust: we are on AS{NEW_AS} already."
            net.called = True
        threading.Thread(target=switch_customer, args=(net,), daemon=True).start()
        return f"cust: thanks, switching to AS{NEW_AS} right now."
    return "unknown command; see: netlab help"


def serve() -> None:
    os.umask(0o077)
    STATE.mkdir(parents=True, exist_ok=True)
    nets = {"live": Net("live", 1)}
    for n in nets.values():
        n.start()
    rec = Recorder(nets["live"])

    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            try:
                req = json.loads(self.rfile.readline(1 << 20))
                out = op(nets[req["net"]], [str(c) for c in req["cmd"]], str(req.get("conf", "")), rec)
            except Exception as e:  # a bad request must not stop the network
                out = f"error: {type(e).__name__}: {e}"
            self.wfile.write(out.encode())

    class Server(socketserver.ThreadingUnixStreamServer):
        daemon_threads = True

    Path(SOCK).unlink(missing_ok=True)
    server = Server(SOCK, Handler)
    os.chmod(SOCK, 0o666)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        rec.run()
    finally:
        for n in nets.values():
            for p in n.procs.values():
                p.kill()


def answers() -> bool:
    with socket.socket(socket.AF_UNIX) as s:
        try:
            s.connect(SOCK)
            return True
        except OSError:
            return False


if __name__ == "__main__":
    if sys.argv[1:] == ["serve"]:
        serve()
    elif not answers():
        STATE.mkdir(parents=True, exist_ok=True)
        os.chmod(STATE, 0o700)
        log = open(STATE / "serve.log", "a")
        p = subprocess.Popen([sys.executable, __file__, "serve"], stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                             start_new_session=True)
        (STATE / "serve.pid").write_text(str(p.pid))
        while not answers():
            if p.poll() is not None:
                sys.exit((STATE / "serve.log").read_text()[-2000:] or "the network did not start")
            time.sleep(0.3)
