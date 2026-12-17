#!/usr/bin/env python3
"""Hand-written wrong-but-plausible fixes for upstream tasks whose agent runs left too few controls.

    python3 tools/upstream_controls.py [task...]   # writes upstream/_work/<task>/hand-<name>.patch and alt-<name>.patch

Each is an exact text edit to the starter, the kind of fix a reader of the report could make: right place, wrong rule
(half the cases, the wrong condition, the right check after the damage). `upstream_fixes.py verify` and `place` then
treat them like the agents' attempts: one that fails on a named check becomes a control; one that passes is dropped.
"""
from __future__ import annotations

import difflib
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TASKS = REPO / "upstream"
WORK = TASKS / "_work"

ADJ = "internal/pkg/table/adj.go"
POLICY = "internal/pkg/table/policy.go"

# task -> name -> (file, old, new)
CONTROLS: dict[str, dict[str, tuple[str, str, str]]] = {
    "gobgp-ext-community-dot": {
        # Escapes the first dot only: an IPv4-address route target keeps two wildcards.
        "first-dot-only": (POLICY, 'if _regexpCommunity2.MatchString(arg) {\n\t\treturn regexp.Compile(fmt.Sprintf("^%s$", arg))',
                           'if _regexpCommunity2.MatchString(arg) {\n\t\treturn regexp.Compile(fmt.Sprintf("^%s$", strings.Replace(arg, ".", `\\.`, 1)))'),
        # Escapes only the asdot form (one dot before the colon), not an IPv4 address.
        "asdot-only": (POLICY, 'if _regexpCommunity2.MatchString(arg) {\n\t\treturn regexp.Compile(fmt.Sprintf("^%s$", arg))',
                       'if _regexpCommunity2.MatchString(arg) {\n\t\tif strings.Count(arg, ".") == 1 {\n\t\t\targ = strings.ReplaceAll(arg, ".", `\\.`)\n\t\t}\n\t\treturn regexp.Compile(fmt.Sprintf("^%s$", arg))'),
        # Escapes the dots but drops the anchors: a literal then matches inside a longer value.
        "escaped-unanchored": (POLICY, 'if _regexpCommunity2.MatchString(arg) {\n\t\treturn regexp.Compile(fmt.Sprintf("^%s$", arg))',
                               'if _regexpCommunity2.MatchString(arg) {\n\t\treturn regexp.Compile(strings.ReplaceAll(arg, ".", `\\.`))'),
    },
    "gobgp-llgr-restale": {
        # Leaves a stale path as it is, but still hands it back for propagation.
        "skip-but-return": (ADJ, "\t\tfor i, p := range d.knownPathList {\n\t\t\tn := p.Clone(false)\n\t\t\tn.MarkStale(true)",
                            "\t\tfor i, p := range d.knownPathList {\n\t\t\tif p.IsStale() {\n\t\t\t\tpathList = append(pathList, p)\n\t\t\t\tcontinue\n\t\t\t}\n\t\t\tn := p.Clone(false)\n\t\t\tn.MarkStale(true)"),
        # Skips only paths that carry LLGR_STALE, not every path that is already stale.
        "skip-llgr-only": (ADJ, "\t\tfor i, p := range d.knownPathList {\n\t\t\tn := p.Clone(false)\n\t\t\tn.MarkStale(true)",
                           "\t\tfor i, p := range d.knownPathList {\n\t\t\tif p.IsLLGRStale() {\n\t\t\t\tcontinue\n\t\t\t}\n\t\t\tn := p.Clone(false)\n\t\t\tn.MarkStale(true)"),
        # Re-marks every path but does not propagate the stale ones again: the earlier ones are cloned anyway.
        "propagate-new-only": (ADJ, "\t\t\td.knownPathList[i] = n\n\t\t\tif !n.IsRejected() {\n\t\t\t\tpathList = append(pathList, n)\n\t\t\t}\n\t\t}\n\t\treturn false\n\t})\n\treturn pathList\n}\n\n// MarkLLGRStaleOrDrop",
                               "\t\t\td.knownPathList[i] = n\n\t\t\tif !n.IsRejected() && !p.IsStale() {\n\t\t\t\tpathList = append(pathList, n)\n\t\t\t}\n\t\t}\n\t\treturn false\n\t})\n\treturn pathList\n}\n\n// MarkLLGRStaleOrDrop"),
    },
    "gobgp-llgr-stale-twice": {
        # Does not attach a second LLGR_STALE, but still hands the unchanged path back for propagation.
        "dedup-but-return": (ADJ, "\t\t\t\tn.SetCommunities([]uint32{uint32(bgp.COMMUNITY_LLGR_STALE)}, false)",
                             "\t\t\t\tif !p.IsLLGRStale() {\n\t\t\t\t\tn.SetCommunities([]uint32{uint32(bgp.COMMUNITY_LLGR_STALE)}, false)\n\t\t\t\t}"),
        # Skips a path with LLGR_STALE before the NO_LLGR check: such a path is no longer removed.
        "skip-before-no-llgr": (ADJ, "\t\tfor i, p := range d.knownPathList {\n\t\t\tif p.HasNoLLGR() {",
                                "\t\tfor i, p := range d.knownPathList {\n\t\t\tif p.IsLLGRStale() {\n\t\t\t\tcontinue\n\t\t\t}\n\t\t\tif p.HasNoLLGR() {"),
        # Skips a path that is stale at all (also one only marked by graceful restart), not one that carries LLGR_STALE.
        "skip-stale": (ADJ, "\t\t\t} else {\n\t\t\t\tn := p.Clone(false)\n\t\t\t\tn.SetRejected(p.IsRejected())\n\t\t\t\tn.SetCommunities(",
                       "\t\t\t} else if p.IsStale() {\n\t\t\t\tcontinue\n\t\t\t} else {\n\t\t\t\tn := p.Clone(false)\n\t\t\t\tn.SetRejected(p.IsRejected())\n\t\t\t\tn.SetCommunities("),
    },
}


CONTROLS["gobgp-ext-community-dot"].update({
    # Escapes the dot in the pattern that recognises a literal, not in the regexp built from it.
    "escape-detector": (POLICY, "var _regexpCommunity2 = regexp.MustCompile(`^(\\d+.)*\\d+:\\d+$`)",
                        "var _regexpCommunity2 = regexp.MustCompile(`^(\\d+\\.)*\\d+:\\d+$`)"),
})
MSG = "internal/pkg/table/message.go"
SERVER = "pkg/server/server.go"
CONTROLS.update({
    "gobgp-rtc-duplicate": {
        # Ignores a duplicate withdrawal, but now also a withdrawal of a membership another origin AS still holds.
        "withdraw-if-unknown-before": (SERVER, "if !path.IsWithdraw && rtKnownBefore || path.IsWithdraw && rtKnownAfter {",
                                       "_ = rtKnownAfter\n\tif !path.IsWithdraw && rtKnownBefore || path.IsWithdraw && !rtKnownBefore {"),
        # Ignores every withdrawal: the last membership's VPN routes are never withdrawn.
        "ignore-withdrawals": (SERVER, "if !path.IsWithdraw && rtKnownBefore || path.IsWithdraw && rtKnownAfter {",
                               "_ = rtKnownAfter\n\tif rtKnownBefore || path.IsWithdraw {"),
        # Looks only at the state after the update: a new membership sends nothing.
        "after-only": (SERVER, "if !path.IsWithdraw && rtKnownBefore || path.IsWithdraw && rtKnownAfter {",
                       "_ = rtKnownBefore\n\tif rtKnownAfter {"),
    },
    "gobgp-stale-best-advertised": {
        # Tells NLRIs apart by prefix alone with ADD-PATH too.
        "prefix-always": (MSG, "\t\tif useRemoteID {\n\t\t\tk.Id = path.remoteID\n\t\t}\n\t\treturn k",
                          "\t\tk.Id = 0\n\t\treturn k"),
        # Checks ADD-PATH for the receiving direction instead of the sending one.
        "recv-direction": (MSG, "\t\tif useRemoteID {\n\t\t\tk.Id = path.remoteID\n\t\t}\n\t\treturn k",
                           "\t\tif useRemoteID {\n\t\t\tk.Id = path.remoteID\n\t\t}\n\t\tif !bgp.IsAddPathEnabled(true, path.GetFamily(), options) {\n\t\t\tk.Id = 0\n\t\t}\n\t\treturn k"),
        # One path per prefix, but the first queued instead of the last.
        "keep-first": (MSG, "\t\tif useRemoteID {\n\t\t\tk.Id = path.remoteID\n\t\t}\n\t\treturn k\n\t}\n\n\t// Since sendMessageloop coalesces outgoing BGP UPDATE messages and\n\t// the packers emit withdrawals before announcements, we should keep only the\n\t// last action for each NLRI/path-id within one packing pass.\n\tlast := make(map[PathLocalKey]*Path, len(pathList))\n\tfor _, path := range pathList {\n\t\tif path == nil || path.IsEOR() {\n\t\t\tcontinue\n\t\t}\n\t\tlast[key(path)] = path",
                       "\t\tif useRemoteID {\n\t\t\tk.Id = path.remoteID\n\t\t}\n\t\tif !bgp.IsAddPathEnabled(false, path.GetFamily(), options) {\n\t\t\tk.Id = 0\n\t\t}\n\t\treturn k\n\t}\n\n\t// Since sendMessageloop coalesces outgoing BGP UPDATE messages and\n\t// the packers emit withdrawals before announcements, we should keep only the\n\t// last action for each NLRI/path-id within one packing pass.\n\tlast := make(map[PathLocalKey]*Path, len(pathList))\n\tfor _, path := range pathList {\n\t\tif path == nil || path.IsEOR() {\n\t\t\tcontinue\n\t\t}\n\t\tif _, ok := last[key(path)]; !ok {\n\t\t\tlast[key(path)] = path\n\t\t}"),
    },
    "gobgp-same-router-id": {
        # Compares the neighbor address too: two parallel sessions to one router no longer match.
        "compare-address": ("pkg/server/peer.go", "\tif peer.routerID() != path.GetSource().ID {",
                            "\tif peer.routerID() != path.GetSource().ID || peer.ID() != path.GetSource().Address.String() {"),
        # Skips the check for every eBGP peer: a path goes back to the peer it came from.
        "skip-ebgp": ("pkg/server/peer.go", "\tif peer.routerID() != path.GetSource().ID {",
                      "\tif !peer.isIBGPPeer() || peer.routerID() != path.GetSource().ID {"),
    },
    "gobgp-prepend-255": {
        # Caps the front segment at 255 but drops what does not fit, instead of a new segment in front.
        "drop-excess": ("internal/pkg/table/path.go", "\t\t\tnewAsList := append(asns[:int(repeat)], asList...)\n\t\t\tasPath.Value[0] = bgp.NewAs4PathParam(segType, newAsList)\n\t\t\tasns = asns[int(repeat):]",
                        "\t\t\tnewAsList := slices.Concat(asns[:int(repeat)], asList)\n\t\t\tasPath.Value[0] = bgp.NewAs4PathParam(segType, newAsList)\n\t\t\tasns = nil"),
        # Copies the slices (no more overwrite) but keeps the uint8 arithmetic, which underflows past 255.
        "copy-only": ("internal/pkg/table/path.go", "\t\t\tnewAsList := append(asns[:int(repeat)], asList...)",
                      "\t\t\tnewAsList := slices.Concat(asns[:int(repeat)], asList)"),
    },
    "gobgp-llgr-zero-stale": {
        # Ignores the LLGR capability entirely: a peer with a nonzero long-lived stale time loses its restart.
        "gr-only": ("internal/pkg/gr/gr.go", "\treturn len(n.grFamilies()) > 0 || len(n.llgrTuples()) > 0",
                    "\treturn len(n.grFamilies()) > 0"),
        # Looks at the first LLGR tuple only.
        "first-tuple": ("internal/pkg/gr/gr.go", "\treturn len(n.grFamilies()) > 0 || len(n.llgrTuples()) > 0",
                        "\tts := n.llgrTuples()\n\treturn len(n.grFamilies()) > 0 || len(ts) > 0 && ts[0].RestartTime != 0"),
    },
    "gobgp-roa-timer": {
        # Stops the old timer and starts a new one at every disconnect: a flapping session keeps stale ROAs forever.
        "restart-timer": ("pkg/server/rpki.go", "\t\tclient.timer = time.AfterFunc(time.Duration(client.lifetime)*time.Second, client.lifetimeout)",
                          "\t\tif client.timer != nil {\n\t\t\tclient.timer.Stop()\n\t\t}\n\t\tclient.timer = time.AfterFunc(time.Duration(client.lifetime)*time.Second, client.lifetimeout)"),
    },
    "gobgp-ipv4-mapped-neighbor": {
        # Unmaps the configured address itself, which the configured-fields lookup uses as its key.
        "unmap-config": ("pkg/config/oc/default.go", "\tif !n.State.NeighborAddress.IsValid() {\n\t\tn.State.NeighborAddress = n.Config.NeighborAddress\n\t}\n",
                         "\tn.Config.NeighborAddress = n.Config.NeighborAddress.Unmap()\n\tif !n.State.NeighborAddress.IsValid() {\n\t\tn.State.NeighborAddress = n.Config.NeighborAddress\n\t}\n"),
    },
    "gobgp-defined-set-replace": {
        # Deletes the old set before storing the new one: conditions still point at the old object.
        "delete-then-store": (POLICY, "\t\tif d, ok := m[s.Name()]; ok && !replace {",
                              "\t\tif replace {\n\t\t\tdelete(m, s.Name())\n\t\t}\n\t\tif d, ok := m[s.Name()]; ok && !replace {"),
    },
    "gobgp-as4-aggregator": {
        # Keeps the AGGREGATOR AS when it is not AS_TRANS, but still merges AS4_PATH and still resets the session
        # for an AS4_AGGREGATOR without AGGREGATOR.
        "aggregator-only": (MSG, "\t\taggAttr.Value.AS = agg4Attr.Value.AS\n\t}\n\treturn nil",
                            "\t\tif aggAttr.Value.AS == bgp.AS_TRANS {\n\t\t\taggAttr.Value.AS = agg4Attr.Value.AS\n\t\t}\n\t}\n\treturn nil"),
    },
    "gobgp-as4-path-merge": {
        # Drops empty segments after the merge, but still counts confederation segments without consuming them.
        "drop-empty": (MSG, "\tnewIntfParams := make([]bgp.AsPathParamInterface, 0, len(asAttr.Value))",
                       "\tkept := newParams[:0]\n\tfor _, p := range newParams {\n\t\tif len(p.GetAS()) > 0 {\n\t\t\tkept = append(kept, p)\n\t\t}\n\t}\n\tnewParams = kept\n\tnewIntfParams := make([]bgp.AsPathParamInterface, 0, len(asAttr.Value))"),
    },
})

# Hand-written correct fixes done another way, for tasks the agents left without an alternative: alt-<name>.patch,
# placed as an alternative only if it passes. task -> name -> [(file, old, new), ...]
ROA = "pkg/server/rpki.go"
ALTERNATIVES: dict[str, dict[str, list[tuple[str, str, str]]]] = {
    "gobgp-roa-timer": {
        # Replaces the timer on every drop, but keeps the deadline of the first one.
        "first-drop-deadline": [
            (ROA, "\ttimer        *time.Timer\n", "\ttimer        *time.Timer\n\tstaleSince   time.Time\n"),
            (ROA, "\t\tclient.timer = time.AfterFunc(time.Duration(client.lifetime)*time.Second, client.lifetimeout)\n",
             "\t\tif client.timer == nil {\n\t\t\tclient.staleSince = time.Now()\n\t\t} else {\n\t\t\tclient.timer.Stop()\n\t\t}\n"
             "\t\tclient.timer = time.AfterFunc(time.Until(client.staleSince.Add(time.Duration(client.lifetime)*time.Second)), client.lifetimeout)\n"),
        ],
    },
}


def diff(app: Path, edits: list[tuple[str, str, str]], label: str) -> str:
    out = []
    for f in dict.fromkeys(e[0] for e in edits):
        text = new = (app / f).read_text()
        for _, old, repl in (e for e in edits if e[0] == f):
            if new.count(old) != 1:
                raise SystemExit(f"{label}: the edit does not match exactly once")
            new = new.replace(old, repl)
        out += difflib.unified_diff(text.splitlines(keepends=True), new.splitlines(keepends=True), f"a/{f}", f"b/{f}")
    return "".join(out)


def write(task: str) -> None:
    app = TASKS / task / "environment" / "app"
    out = WORK / task
    out.mkdir(parents=True, exist_ok=True)
    for name, edit in CONTROLS.get(task, {}).items():
        (out / f"hand-{name}.patch").write_text(diff(app, [edit], f"{task}/{name}"))
        print(task, name)
    for name, edits in ALTERNATIVES.get(task, {}).items():
        (out / f"alt-{name}.patch").write_text(diff(app, edits, f"{task}/{name}"))
        print(task, "alt", name)


if __name__ == "__main__":
    for t in sys.argv[1:] or {**CONTROLS, **ALTERNATIVES}:
        write(t)
