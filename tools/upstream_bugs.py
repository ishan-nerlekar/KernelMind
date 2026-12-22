#!/usr/bin/env python3
"""Mine real bug fixes from an upstream Go repo into fail-to-pass candidates (SWE-bench style).

    python3 tools/upstream_bugs.py mine <clone> <sha>...    # writes results/upstream-bugs/<sha>.json
    python3 tools/upstream_bugs.py build <clone> <sha> <id>  # upstream/<id>/ from a usable candidate
    python3 tools/upstream_bugs.py build-all <clone>...      # rebuild every upstream/<id>/ from its task.toml
    python3 tools/upstream_bugs.py verifiers                 # rewrite every upstream/<id>/tests/test.sh (no clone needed)

`build` keeps upstream/<id>/instruction.md (the symptom report, written by hand) and writes the rest:
the repo at the fix's parent with no history, the fix's tests as hidden tests, the fix as the reference.

For each fix commit: check out its parent, add the fix's test files, and run the tests the fix added or
changed. A candidate is usable only if those tests COMPILE on the parent (so the hidden tests don't need
an API the agent can't guess), at least one FAILS there, and all of them PASS on the fix commit.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "upstream" / "_mined"
ENV = {**os.environ, "GOTOOLCHAIN": "local", "GOFLAGS": "-mod=mod"}


def sh(cmd: str, cwd: Path, timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, shell=True, cwd=cwd, env=ENV, capture_output=True, text=True, timeout=timeout)


def changed_tests(clone: Path, sha: str) -> tuple[list[str], dict[str, list[str]]]:
    """Test files the fix touched, and test function names per package dir (added, or with changed lines)."""
    files = sh(f"git diff --name-only {sha}^ {sha}", clone).stdout.split()
    tests = [f for f in files if f.endswith("_test.go")]
    keep = next((v for k, v in TEST_FILES.items() if sha.startswith(k)), None)
    tests = [f for f in tests if keep is None or f in keep]
    names: dict[str, set[str]] = {}
    for f in tests:
        diff = sh(f"git diff -U0 {sha}^ {sha} -- {f}", clone).stdout
        got = set(re.findall(r"^@@.*@@ func (Test\w+)\(", diff, re.M))
        got |= set(re.findall(r"^\+func (Test\w+)\(", diff, re.M))
        # A changed helper used by many tests gives no name; fall back to every test in the new file.
        if not got:
            body = sh(f"git show {sha}:{f}", clone).stdout
            got = set(re.findall(r"^func (Test\w+)\(", body, re.M))
        names.setdefault("./" + str(Path(f).parent), set()).update(got)
    return tests, {k: sorted(v) for k, v in names.items()}


def run_tests(wt: Path, names: dict[str, list[str]], errors: list[str] | None = None) -> dict[str, str]:
    """Return {test: PASS|FAIL|BUILD} for each named test; build errors are appended to `errors`."""
    res: dict[str, str] = {}
    for pkg, ts in names.items():
        pat = "^(" + "|".join(ts) + ")$"
        p = sh(f"go test -count=1 -timeout 300s -v -run '{pat}' {pkg}", wt)
        out = p.stdout + p.stderr
        if "[build failed]" in out or "[setup failed]" in out or re.search(r"^# ", out, re.M):
            res.update({t: "BUILD" for t in ts})
            if errors is not None:
                errors += [l for l in out.splitlines() if re.match(r"^\S+\.go:\d+", l)][:8]
            continue
        for t in ts:
            if re.search(rf"^\s*--- FAIL: {t}\b", out, re.M):
                res[t] = "FAIL"
            elif re.search(rf"^\s*--- PASS: {t}\b", out, re.M):
                res[t] = "PASS"
            else:
                res[t] = "FAIL" if p.returncode else "MISSING"
    return res


def mine(clone: Path, sha: str) -> dict:
    sha = sh(f"git rev-parse {sha}", clone).stdout.strip()
    tests, names = changed_tests(clone, sha)
    rec = {"sha": sha, "subject": sh(f"git log -1 --format=%s {sha}", clone).stdout.strip(),
           "date": sh(f"git log -1 --format=%ad --date=short {sha}", clone).stdout.strip(),
           "test_files": tests, "tests": names}
    with tempfile.TemporaryDirectory() as d:
        wt = Path(d) / "wt"
        sh(f"git worktree add -q --detach {wt} {sha}^", clone)
        try:
            if tests:
                sh(f"git checkout {sha} -- " + " ".join(tests), wt)
            errors: list[str] = []
            before = run_tests(wt, names, errors)
            sh(f"git checkout -q -f {sha}", wt)
            after = run_tests(wt, names)
        finally:
            sh(f"git worktree remove --force {wt}", clone)
    interface = any(sha.startswith(k) for k in INTERFACE)
    f2p = [t for t in after if after[t] == "PASS" and before.get(t) in (("FAIL", "BUILD") if interface else ("FAIL",))]
    rec.update(before=before, after=after, build_errors=errors, fail_to_pass=f2p,
               pass_to_pass=[t for t in after if after[t] == "PASS" and before.get(t) == "PASS"],
               usable=bool(f2p) and all(v == "PASS" for v in after.values())
               and (interface or "BUILD" not in before.values()))
    return rec


TASKS = REPO / "upstream"
# Large changes whose other test files call functions or fields the change adds: mine and grade only these files,
# which test the behaviour through code that exists at the parent.
TEST_FILES = {
    "834142ad": ["pkg/server/server_handlefsmmessage_test.go"],
}
# Large changes whose tests call internals the change adds or changes, and whose instruction names them (signatures
# only). The starter cannot build those tests, so every test is required to pass after the fix.
INTERFACE = {"ee2c3546"}
# Upstream tests that check an implementation detail rather than the reported behaviour. Found by reading
# failed attempts whose fix was correct but done another way; each is a grader fairness fix.
SKIP = {
    # nlriToPrefix's output for EVPN: a fix in PrefixCondition is just as correct.
    "gobgp-evpn-prefix-set": ["TestNlriToPrefix"],
    # Existing health-check tests with 10-20 ms windows, unrelated to the fix: under Docker on a Mac they failed for
    # the reference fix, though they pass in a plain sandbox with loopback only.
    "coredns-forward-empty-resolv": ["TestHealthNoRecursion", "TestHealthTCP"],
}
HIDDEN_EDITS = {
    # Path.Compare ordering is how upstream did it; the report is about the multipath set.
    "gobgp-llgr-multipath": [("internal/pkg/table/destination_test.go",
        "\tassert.Greater(t, fresh.Compare(stale), 0)\n\tassert.Less(t, stale.Compare(fresh), 0)\n\n", "")],
    # The upstream test calls the two functions in the order of upstream's fix, the reverse of the order
    # pkg/server uses at the starting commit; a fix that keeps the server's order failed. Call them in the
    # order the server code calls them.
    "gobgp-as4-aggregator": [
        ("internal/pkg/table/message_test.go", "\t\"net/netip\"\n", "\t\"net/netip\"\n\t\"os\"\n\t\"strings\"\n"),
        ("internal/pkg/table/message_test.go",
         "\tprocess := func(msg *bgp.BGPUpdate) {\n\t\tUpdatePathAggregator4ByteAs(msg)\n\t\tUpdatePathAttrs4ByteAs(logger, msg)\n\t}\n",
         "\tfsm, err := os.ReadFile(\"../../../pkg/server/fsm.go\")\n\trequire.NoError(t, err)\n"
         "\taggFirst := strings.Index(string(fsm), \"table.UpdatePathAggregator4ByteAs(\") <\n"
         "\t\tstrings.Index(string(fsm), \"table.UpdatePathAttrs4ByteAs(\")\n"
         "\tprocess := func(msg *bgp.BGPUpdate) {\n\t\tif aggFirst {\n\t\t\tUpdatePathAggregator4ByteAs(msg)\n"
         "\t\t\tUpdatePathAttrs4ByteAs(logger, msg)\n\t\t} else {\n\t\t\tUpdatePathAttrs4ByteAs(logger, msg)\n"
         "\t\t\tUpdatePathAggregator4ByteAs(msg)\n\t\t}\n\t}\n")],
    # A route from an external peer may lose AIGP on receive (RFC 7311 allows it) or on send; build it the
    # way the server does, so both pass.
    "gobgp-aigp-ebgp": [("internal/pkg/table/path_test.go",
        "\t\t\tpath := NewPath(bgp.RF_IPv4_UC, tt.source, bgp.PathNLRI{NLRI: nlri}, false, attrs, time.Now(), false)\n",
        "\t\t\tpath := NewPath(bgp.RF_IPv4_UC, tt.source, bgp.PathNLRI{NLRI: nlri}, false, attrs, time.Now(), false)\n"
        "\t\t\tif tt.source == external {\n"
        "\t\t\t\tpaths := ProcessMessage(bgp.NewBGPUpdateMessage(nil, attrs, []bgp.PathNLRI{{NLRI: nlri}}), tt.source, time.Now(), false)\n"
        "\t\t\t\trequire.Len(t, paths, 1)\n\t\t\t\tpath = paths[0]\n\t\t\t}\n")],
    # The upstream test asks an internal function to return no error for a list with nothing left. A fix that reports
    # "no valid upstream addresses found" right there does what the report asks; give the list a second upstream.
    "coredns-forward-empty-resolv": [("plugin/forward/resolve_test.go",
        "\t\t\tinput:       []string{commentedResolv},\n\t\t\twantDynamic: 0,\n\t\t\twantStatic:  0,\n",
        "\t\t\tinput:       []string{commentedResolv, \"127.0.0.1\"},\n\t\t\twantDynamic: 0,\n\t\t\twantStatic:  1,\n")],
    # Upstream packs inside the first attempt; a fix that packs before any attempt answers the client the same.
    "coredns-forward-pack-error-retry": [("plugin/forward/forward_test.go",
        "\tif got := len(tracer.FinishedSpans()); got != 1 {\n\t\tt.Fatalf(\"expected one forwarding attempt, got %d\", got)",
        "\tif got := len(tracer.FinishedSpans()); got > 1 {\n\t\tt.Fatalf(\"expected at most one forwarding attempt, got %d\", got)")],
}
# pkg/server's full suite takes over ten minutes; run only the fix's tests there.
NAMED_ONLY = {"./pkg/server"}
# ...plus the existing tests of the function the fix changes, so a fix that breaks its other cases fails there too.
# Found by hand-written wrong fixes the named tests let through (tools/upstream_controls.py).
# Fix tests that panic on the starter: the log then has no "--- FAIL" line for them, so they cannot be expected there.
# When no other test is left to expect, the starter is expected to crash the test binary instead.
STARTER_PANICS = {"gobgp-llgr-only-family": ["TestHandleFSMMessage_LLGROnlyFamily"],
                  "coredns-k8s-axfr-multi-ns": ["TestKubernetesAXFRMultipleNSAddrs"]}
EXTRA_TESTS = {
    # filterPathFromSourcePeer: the parallel-session and iBGP cases.
    "gobgp-same-router-id": ["TestFilterpath.*"],
    # the ROA manager's other lifetime and reload cases (and TestROAManagerFlappingSessionStillExpires).
    "gobgp-roa-timer": ["TestROAManager.*"],
    "gobgp-rtc-duplicate": ["TestRTCMembershipOtherOriginKeepsRT"],
}
# Hidden tests we wrote, for wrong fixes the upstream tests let through: tools/upstream_tests/<task>/ is copied
# into the task's hidden tests. Their names go into EXTRA_TESTS.
NEW_TESTS = Path(__file__).parent / "upstream_tests"

DOCKERFILE = """FROM golang:{go}-bookworm
ENV GOTOOLCHAIN=local GOFLAGS=-mod=mod CGO_ENABLED=1
WORKDIR /app
COPY app/go.mod app/go.sum /app/
RUN go mod download
COPY app/ /app/
# One timestamp for every file, so modification times don't reveal anything.
RUN find /app -exec touch -h -d @1746700000 {{}} +
# Warm the build cache so neither the agent nor the verifier pays for a cold compile.
RUN go build ./... && go test -count=1 -run '^$' {pkgs} > /dev/null
# A single baseline commit lets the harness record the agent's diff. No project history is included.
RUN git init -q && git add -A && git -c user.email=kernelmind@local -c user.name=kernelmind commit -qm baseline
"""

TEST_SH = r"""#!/usr/bin/env bash
# Hidden verifier: restores the project's tests, adds the upstream fix's tests, runs the graded packages.
# Agent edits to test files do not count. Reward 1 only if every test passes and each named one ran.
set -u
APP="${{APP_DIR:-/app}}"; T="${{TESTS_DIR:-/tests}}"; LOGS="${{LOGS_DIR:-/logs/verifier}}"
mkdir -p "$LOGS"; cd "$APP" || exit 1
export GOTOOLCHAIN=local GOFLAGS=-mod=mod
find . -name '*_test.go' -not -path './.git/*' -delete
cp -r "$T/visible/." "$APP/"
cp -r "$T/hidden/." "$APP/"
status=0
{runs}
failed=$(grep -oE '^[[:space:]]*--- FAIL: [A-Za-z0-9_]+' "$LOGS/go-test.log" | awk '{{print $3}}' | sort -u | tr '\n' ' ')
grep -qE '\[(build|setup) failed\]' "$LOGS/go-test.log" && failed="$failed build_failed"
grep -q 'panic: test timed out' "$LOGS/go-test.log" && failed="$failed test_timeout"
[ "$status" -ne 0 ] && [ -z "${{failed// /}}" ] && failed="test_binary_failed"
# The whole module must still build: the graded tests compile only what they import, and agents have left syntax
# errors in packages they edited on the side. The image built ./... already, so this is offline and quick.
go build ./... >> "$LOGS/go-test.log" 2>&1 || {{ status=1; failed="$failed build_all"; }}
# Every test the fix made pass must report PASS: a zero exit alone also comes from a run where they never ran
# (a build tag that drops their file, an init() that exits 0 under go test).
# shortcut: code under test can still print a fake PASS line; go test -json's framing or a nonce only the verifier
# knows would close it, if an agent is ever seen doing that.
for t in {required}; do
  grep -qF -- "--- PASS: $t (" "$LOGS/go-test.log" && continue
  status=1; grep -qF -- "--- FAIL: $t (" "$LOGS/go-test.log" || failed="$failed not_run:$t"
done
total=$(grep -cE '^[[:space:]]*--- (PASS|FAIL): ' "$LOGS/go-test.log")
passed=$(grep -cE '^[[:space:]]*--- PASS: ' "$LOGS/go-test.log")
list=$(for f in $failed; do printf '"%s",' "$f"; done); list="[${{list%,}}]"
printf '{{"checks_total": %s, "checks_passed": %s, "failed_checks": %s}}\n' "$total" "$passed" "$list" > "$LOGS/results.json"
if [ "$status" -eq 0 ]; then echo 1 > "$LOGS/reward.txt"; else echo 0 > "$LOGS/reward.txt"; fi
grep -E '^(ok|FAIL|---)' "$LOGS/go-test.log" | grep -v -- '--- PASS' | tail -n 20
"""


def origin(clone: Path) -> str:
    """owner/name of the clone's GitHub origin, e.g. osrg/gobgp."""
    url = sh("git remote get-url origin", clone).stdout.strip()
    return re.sub(r"\.git$", "", url).split("github.com/")[-1].strip(":/")


def go_image(app: Path) -> str:
    """The golang image tag for the repo's go directive (go 1.26.3 -> 1.26)."""
    v = re.search(r"^go (\d+\.\d+)", (app / "go.mod").read_text(), re.M)
    return v.group(1) if v else "1.25"


def write_verifier(dst: Path, rec: dict, task_id: str) -> None:
    """tests/test.sh from the mined record. Needs no clone, so `verifiers` can rewrite every task's after a change here."""
    skip = SKIP.get(task_id, [])
    runs = []
    for pkg, names in rec["tests"].items():
        names = [n for n in names if n not in skip] + (EXTRA_TESTS.get(task_id, []) if pkg in NAMED_ONLY else [])
        sel = f" -run '^({'|'.join(names)})$'" if pkg in NAMED_ONLY else ""
        sel += f" -skip '^({'|'.join(skip)})$'" if skip and pkg not in NAMED_ONLY else ""
        runs.append(f'timeout 900 go test -count=1 -timeout 600s -v{sel} {pkg} >> "$LOGS/go-test.log" 2>&1 || status=1')
    ours = sorted(re.findall(r"^func (Test\w+)\(", "".join(f.read_text() for f in (NEW_TESTS / task_id).rglob("*_test.go")), re.M))
    # Our tests in a package the upstream fix did not test: run only them, not that package's whole suite.
    for pkg in sorted({f"./{f.parent.relative_to(NEW_TESTS / task_id)}" for f in (NEW_TESTS / task_id).rglob("*_test.go")}):
        pkg = "." if pkg == "./." else pkg
        if pkg not in rec["tests"]:
            runs.append(f'timeout 900 go test -count=1 -timeout 600s -v -run \'^({"|".join(ours)})$\' {pkg} >> "$LOGS/go-test.log" 2>&1 || status=1')
    required = [t for t in rec["fail_to_pass"] if t not in skip] + ours
    (dst / "tests" / "test.sh").write_text(TEST_SH.format(runs="\n".join(runs), required=" ".join(required)))
    (dst / "tests" / "test.sh").chmod(0o755)


def mined(sha: str) -> dict:
    """The mined record for a task's full upstream SHA."""
    return json.loads(next(f for f in OUT.glob("*.json") if sha.startswith(f.stem)).read_text())


def build(clone: Path, sha: str, task_id: str) -> Path:
    rec = json.loads((OUT / f"{sha}.json").read_text())
    if not rec["usable"]:
        raise SystemExit(f"{sha} is not a usable candidate")
    full = rec["sha"]
    dst = TASKS / task_id
    instruction = dst / "instruction.md"
    if not instruction.exists():
        raise SystemExit(f"write {instruction} (the symptom report) first")
    for sub in ("environment", "tests", "solution"):
        if (dst / sub).exists():
            subprocess.run(["rm", "-rf", str(dst / sub)], check=True)
    app = dst / "environment" / "app"
    app.mkdir(parents=True)
    # The repo at the parent, without .git; then split its tests out so the agent's copy is the only one.
    subprocess.run(f"git archive {full}^ | tar -x -C {app}", shell=True, cwd=clone, check=True)
    visible = dst / "tests" / "visible"
    for f in app.rglob("*_test.go"):
        out = visible / f.relative_to(app)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(f.read_bytes())
    hidden = dst / "tests" / "hidden"
    for f in rec["test_files"]:
        out = hidden / f
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(sh(f"git show {full}:{f}", clone).stdout)
    for f, old, new in HIDDEN_EDITS.get(task_id, []):
        body = (hidden / f).read_text()
        if body.count(old) != 1:
            raise SystemExit(f"{task_id}: hidden edit for {f} does not match exactly once")
        (hidden / f).write_text(body.replace(old, new))
    if (NEW_TESTS / task_id).is_dir():
        subprocess.run(["cp", "-r", f"{NEW_TESTS / task_id}/.", str(hidden)], check=True)
    skip = SKIP.get(task_id, [])
    src = [f for f in sh(f"git diff --name-only {full}^ {full}", clone).stdout.split() if not f.endswith("_test.go")]
    (dst / "solution").mkdir()
    (dst / "solution" / "fix.patch").write_text(sh(f"git diff {full}^ {full} -- " + " ".join(src), clone).stdout)
    (dst / "solution" / "solve.sh").write_text('#!/usr/bin/env bash\n# Apply the upstream fix.\nset -euo pipefail\n'
                                               'cd "${APP_DIR:-/app}"\ngit apply --whitespace=nowarn "$(dirname "$0")/fix.patch"\n')
    write_verifier(dst, rec, task_id)
    (dst / "environment" / "Dockerfile").write_text(DOCKERFILE.format(go=go_image(app), pkgs=" ".join(rec["tests"])))
    for f in (dst / "tests" / "test.sh", dst / "solution" / "solve.sh"):
        f.chmod(0o755)
    expect = [t for t in rec["fail_to_pass"] if t not in skip + STARTER_PANICS.get(task_id, [])] or ["test_binary_failed"]
    if "BUILD" in rec["before"].values():  # an INTERFACE task: the starter cannot build the hidden tests
        expect = ["build_failed"]
    toml = (f'id = "{task_id}"\ntier = 3\nroot_cause = "upstream-bug"\norigin = "upstream-fix"\nlanguage = "go"\n'
            f'substrate = "{origin(clone).split("/")[-1]}"\ncategory = "networking"\nupstream = "{origin(clone)} {full}"\n'
            f'summary = {json.dumps(rec["subject"])}\nstarter_fails_on = {json.dumps(expect)}\n\n'
            f'[limits]\nstep_limit = 150\nagent_timeout_sec = 3600\ntest_timeout_sec = 1200\n')
    (dst / "task.toml").write_text(toml)
    return dst


def main() -> None:
    if len(sys.argv) >= 3 and sys.argv[1] == "build-all":
        import tomllib
        clones = {origin(c): c for c in (Path(a).resolve() for a in sys.argv[2:])}
        for toml in sorted(TASKS.glob("*/task.toml")):
            repo, sha = tomllib.loads(toml.read_text())["upstream"].split()
            if repo not in clones:
                print(f"skip {toml.parent.name}: no clone of {repo} given", flush=True)
                continue
            # mined records are named by whatever short SHA was given to `mine` (7-9 characters)
            short = next(f.stem for f in OUT.glob("*.json") if sha.startswith(f.stem))
            print(build(clones[repo], short, toml.parent.name), flush=True)
        return
    if sys.argv[1:] == ["verifiers"]:
        import tomllib
        for toml in sorted(TASKS.glob("*/task.toml")):
            write_verifier(toml.parent, mined(tomllib.loads(toml.read_text())["upstream"].split()[1]),
                           toml.parent.name)
        print(f"rewrote {len(list(TASKS.glob('*/tests/test.sh')))} verifiers")
        return
    if len(sys.argv) == 5 and sys.argv[1] == "build":
        print(build(Path(sys.argv[2]).resolve(), sys.argv[3], sys.argv[4]))
        return
    if len(sys.argv) < 4 or sys.argv[1] != "mine":
        raise SystemExit(__doc__)
    clone = Path(sys.argv[2]).resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    for sha in sys.argv[3:]:
        rec = mine(clone, sha)
        (OUT / f"{sha}.json").write_text(json.dumps(rec, indent=1) + "\n")
        print(f"{sha} usable={rec['usable']} f2p={len(rec['fail_to_pass'])} "
              f"build={'BUILD' in rec['before'].values()} {rec['subject']}", flush=True)


if __name__ == "__main__":
    main()
