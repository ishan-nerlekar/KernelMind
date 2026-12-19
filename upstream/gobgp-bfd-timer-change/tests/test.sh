#!/usr/bin/env bash
# Hidden verifier: restores the project's tests, adds the upstream fix's tests, runs the graded packages.
# Agent edits to test files do not count. Reward 1 only if every test passes and each named one ran.
set -u
APP="${APP_DIR:-/app}"; T="${TESTS_DIR:-/tests}"; LOGS="${LOGS_DIR:-/logs/verifier}"
mkdir -p "$LOGS"; cd "$APP" || exit 1
export GOTOOLCHAIN=local GOFLAGS=-mod=mod
find . -name '*_test.go' -not -path './.git/*' -delete
cp -r "$T/visible/." "$APP/"
cp -r "$T/hidden/." "$APP/"
status=0
timeout 900 go test -count=1 -timeout 600s -v -run '^(TestBFDDynamicUpdateKeepsGlobalBindToDevice|TestBFDInferredSourceConfigUpdates|Test_AddPeerLocalAddressAndBindInterface|Test_AddPeerTimerChangeKeepsSession|Test_ApplyConfigNotUpKeepsFloor|Test_ApplyConfigRxChangeStartsPollSequence|Test_ApplyConfigUpHoldsUntilFinal|Test_ApplyNextConfigWaitsForPollSequence|Test_BgpUpdatePeerLocalAddress|Test_RxPacketFinalThenUpOrdering)$' ./pkg/server >> "$LOGS/go-test.log" 2>&1 || status=1
failed=$(grep -oE '^[[:space:]]*--- FAIL: [A-Za-z0-9_]+' "$LOGS/go-test.log" | awk '{print $3}' | sort -u | tr '\n' ' ')
grep -qE '\[(build|setup) failed\]' "$LOGS/go-test.log" && failed="$failed build_failed"
grep -q 'panic: test timed out' "$LOGS/go-test.log" && failed="$failed test_timeout"
[ "$status" -ne 0 ] && [ -z "${failed// /}" ] && failed="test_binary_failed"
# The whole module must still build: the graded tests compile only what they import, and agents have left syntax
# errors in packages they edited on the side. The image built ./... already, so this is offline and quick.
go build ./... >> "$LOGS/go-test.log" 2>&1 || { status=1; failed="$failed build_all"; }
# Every test the fix made pass must report PASS: a zero exit alone also comes from a run where they never ran
# (a build tag that drops their file, an init() that exits 0 under go test).
# shortcut: code under test can still print a fake PASS line; go test -json's framing or a nonce only the verifier
# knows would close it, if an agent is ever seen doing that.
for t in TestBFDDynamicUpdateKeepsGlobalBindToDevice TestBFDInferredSourceConfigUpdates Test_AddPeerLocalAddressAndBindInterface Test_AddPeerTimerChangeKeepsSession Test_ApplyConfigNotUpKeepsFloor Test_ApplyConfigRxChangeStartsPollSequence Test_ApplyConfigUpHoldsUntilFinal Test_ApplyNextConfigWaitsForPollSequence Test_BgpUpdatePeerLocalAddress Test_RxPacketFinalThenUpOrdering; do
  grep -qF -- "--- PASS: $t (" "$LOGS/go-test.log" && continue
  status=1; grep -qF -- "--- FAIL: $t (" "$LOGS/go-test.log" || failed="$failed not_run:$t"
done
total=$(grep -cE '^[[:space:]]*--- (PASS|FAIL): ' "$LOGS/go-test.log")
passed=$(grep -cE '^[[:space:]]*--- PASS: ' "$LOGS/go-test.log")
list=$(for f in $failed; do printf '"%s",' "$f"; done); list="[${list%,}]"
printf '{"checks_total": %s, "checks_passed": %s, "failed_checks": %s}\n' "$total" "$passed" "$list" > "$LOGS/results.json"
if [ "$status" -eq 0 ]; then echo 1 > "$LOGS/reward.txt"; else echo 0 > "$LOGS/reward.txt"; fi
grep -E '^(ok|FAIL|---)' "$LOGS/go-test.log" | grep -v -- '--- PASS' | tail -n 20
