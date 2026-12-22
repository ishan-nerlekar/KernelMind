#!/usr/bin/env python3
"""Hand-written wrong-but-plausible fixes for upstream tasks whose agent runs left too few controls.

    python3 tools/upstream_controls.py [task...]   # writes upstream/_work/<task>/hand-<name>.patch and alt-<name>.patch

Each is an exact text edit to the starter, the kind of fix a reader of the report could make: right place, wrong rule
(half the cases, the wrong condition, the right check after the damage). `upstream_fixes.py verify` and `place` then
treat them like the agents' attempts: one that fails on a named check becomes a control; one that passes is dropped.
"""
from __future__ import annotations

import difflib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TASKS = REPO / "upstream"
WORK = TASKS / "_work"

ADJ = "internal/pkg/table/adj.go"
POLICY = "internal/pkg/table/policy.go"
PROXY = "plugin/pkg/proxy/connect.go"
TSIG = "plugin/tsig/tsig.go"
XFR = "plugin/kubernetes/xfr.go"
SECONDARY = "plugin/file/secondary.go"
BACKEND = "plugin/backend_lookup.go"
TRANSFER = "plugin/transfer/transfer.go"
RESOLVE = "plugin/forward/resolve.go"
K8SEXT = "plugin/k8s_external/msg_to_dns.go"

# task -> name -> (file, old, new)
CONTROLS: dict[str, dict[str, tuple[str, str, str]]] = {
    "coredns-auto-first-file": {
        # Remembers the first file, and still loads the last one.
        "still-loads-last": ("plugin/auto/walk.go", "origin, path, previous)\n\t\t}\n\t\tseen[origin] = cleanPath\n", "origin, path, previous)\n\t\t} else {\n\t\t\tseen[origin] = cleanPath\n\t\t}\n"),
    },
    "coredns-autopath-zone-damage": {
        # Copies the answer after it has been shifted in place.
        "copies-too-late": ("plugin/autopath/cname.go", "\t\tm.Answer[0] = &dns.CNAME{", "\t\tm.Answer = append([]dns.RR(nil), m.Answer...)\n\t\tm.Answer[0] = &dns.CNAME{"),
        # Leaves the owner's slice alone by adding the CNAME at the end, after the records it points to.
        "cname-last": ("plugin/autopath/cname.go", "\t\tm.Answer = append(m.Answer, nil)\n\t\tcopy(m.Answer[1:], m.Answer)\n\t\tm.Answer[0] = &dns.CNAME{", "\t\tm.Answer = append(m.Answer[:len(m.Answer):len(m.Answer)], nil)\n\t\tm.Answer[len(m.Answer)-1] = &dns.CNAME{"),
    },
    "coredns-cache-verify-coalesce": {
        # Tracks the refresh for the timeout only, and forgets the recheck interval that already used it.
        "timeout-only": ("plugin/cache/handler.go", "trackRefresh := failureRecheck > 0", "trackRefresh := c.verifyStaleTimeout > 0"),
    },
    "coredns-dns64-prefix-len": {
        # Rejects the reported length only.
        "only-72": ("plugin/dns64/setup.go", "if n%8 != 0 || n < 32 || n > 96 {", "if n%8 != 0 || n < 32 || n > 96 || n == 72 {"),
        # Takes 64 as the longest prefix: the default /96 is refused.
        "max-64": ("plugin/dns64/setup.go", "if n%8 != 0 || n < 32 || n > 96 {", "if n%8 != 0 || n < 32 || n > 64 {"),
    },
    "coredns-dnstap-flush-deadlock": {
        # Deferred calls run in reverse: this one still runs before the deferred unlock.
        "deferred-remove": ("plugin/dnstap/listener.go", "\t\t\t\t\tl.removeClient(c)\n\t\t\t\t\treturn\n", "\t\t\t\t\tdefer l.removeClient(c)\n\t\t\t\t\treturn\n"),
        # Goes on to the other clients, still removing this one under the read lock.
        "no-return": ("plugin/dnstap/listener.go", "\t\t\t\t\tl.removeClient(c)\n\t\t\t\t\treturn\n", "\t\t\t\t\tl.removeClient(c)\n"),
    },
    "coredns-ready-shutdown-lock": {
        # Marks the server down first, and still holds the lock through the shutdown.
        "lock-still-held": ("plugin/ready/ready.go", "\t\treturn nil\n\t}\n\n\tuniqAddr.Unset(rd.Addr)", "\t\treturn nil\n\t}\n\trd.done = false\n\n\tuniqAddr.Unset(rd.Addr)"),
    },
    "coredns-autopath-nil-reply": {
        # Skips the nil reply, then answers for the plugin that chose to stay silent.
        "invents-a-reply": ("plugin/autopath/autopath.go", "\t\tif nw.Msg.Rcode == dns.RcodeNameError {", "\t\tif nw.Msg == nil {\n\t\t\tnw.Msg = new(dns.Msg)\n\t\t\tnw.Msg.SetReply(r)\n\t\t}\n\n\t\tif nw.Msg.Rcode == dns.RcodeNameError {"),
    },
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
    "coredns-cache-verify-coalesce": {
        # Leaves trackRefresh to the recheck interval and adds the timeout where the flag is taken and given back.
        "at-each-use": [
            ("plugin/cache/handler.go", "if !trackRefresh || i.beginRefresh(now, failureRecheck) {", "if !trackRefresh && c.verifyStaleTimeout == 0 || i.beginRefresh(now, failureRecheck) {"),
            ("plugin/cache/handler.go", "\t\tif failureRecheck > 0 {\n\t\t\ti.endRefresh(now(), failureRecheck, cw.refreshed)\n\t\t}\n", "\t\ti.endRefresh(now(), failureRecheck, cw.refreshed)\n"),
        ],
    },
    "coredns-transfer-empty-batch": {
        # Looks for the SOA only in a batch that has records; the loops below do nothing for an empty one.
        "guard-the-index": [(TRANSFER, "\t\tif x, ok := records[0].(*dns.SOA); ok && soa == nil {\n\t\t\tsoa = x\n\t\t}\n",
                             "\t\tif soa == nil && len(records) > 0 {\n\t\t\tsoa, _ = records[0].(*dns.SOA)\n\t\t}\n")],
    },
    "coredns-k8s-external-nil": {
        # Turns a missing reply into an error in one place, instead of a nil check at each of the four callers.
        "one-helper": [
            (K8SEXT, "e.upstream.Lookup(ctx, state, dns.Fqdn(s.Host), dns.TypeA)", "e.lookup(ctx, state, dns.Fqdn(s.Host), dns.TypeA)"),
            (K8SEXT, "e.upstream.Lookup(ctx, state, dns.Fqdn(s.Host), dns.TypeAAAA)", "e.lookup(ctx, state, dns.Fqdn(s.Host), dns.TypeAAAA)"),
            (K8SEXT, "e.upstream.Lookup(ctx, state, addr, dns.TypeA)", "e.lookup(ctx, state, addr, dns.TypeA)"),
            (K8SEXT, "e.upstream.Lookup(ctx, state, addr, dns.TypeAAAA)", "e.lookup(ctx, state, addr, dns.TypeAAAA)"),
            (K8SEXT, "import (\n\t\"context\"\n", "import (\n\t\"context\"\n\t\"errors\"\n"),
            (K8SEXT, "func (e *External) a(ctx context.Context,", "func (e *External) lookup(ctx context.Context, state request.Request, name string, qtype uint16) (*dns.Msg, error) {\n"
             "\tresp, err := e.upstream.Lookup(ctx, state, name, qtype)\n\tif err == nil && resp == nil {\n\t\terr = errors.New(\"no reply from upstream\")\n\t}\n\treturn resp, err\n}\n\nfunc (e *External) a(ctx context.Context,"),
        ],
    },
    "coredns-forward-empty-resolv": {
        # Decides on the parse error's text, where the hostname case already does, and leaves the parser as it is.
        "skip-by-message": [
            ("plugin/forward/resolve.go", '\t\tif !strings.Contains(parseErr.Error(), "not an IP address or file") {\n\t\t\treturn nil, parseErr\n\t\t}\n',
             '\t\tif strings.Contains(parseErr.Error(), "no nameservers found") {\n\t\t\tlog.Warningf("No nameservers in %q, skipping it", h)\n\t\t\tcontinue\n\t\t}\n\t\tif !strings.Contains(parseErr.Error(), "not an IP address or file") {\n\t\t\treturn nil, parseErr\n\t\t}\n'),
        ],
    },
    "coredns-cache-soa-less-nodata": {
        # Builds the CNAME map in one pass and follows it, instead of searching the answer at every step.
        "cname-map": [
            ("plugin/cache/cache.go", "\t\"net\"\n\t\"time\"\n", "\t\"net\"\n\t\"strings\"\n\t\"time\"\n"),
            ("plugin/cache/cache.go", "\n\treturn true, hash(qname, m.Question[0].Qtype, m.Question[0].Qclass, do, cd)\n}\n",
             "\tif t == response.NoError && !hasSOA(m) && len(m.Answer) > 0 && !answersQuestion(m) {\n\t\treturn false, 0\n\t}\n"
             "\n\treturn true, hash(qname, m.Question[0].Qtype, m.Question[0].Qclass, do, cd)\n}\n"
             "\n// answersQuestion reports whether the answer holds a record of the queried type at the end of the CNAME chain that\n"
             "// starts at the question. A chain that loops or forks has no end and answers nothing.\n"
             "func answersQuestion(m *dns.Msg) bool {\n\tq := m.Question[0]\n\tif q.Qtype == dns.TypeANY {\n\t\treturn true\n\t}\n"
             "\tnext, forks := map[string]string{}, map[string]bool{}\n\tfor _, rr := range m.Answer {\n"
             "\t\tif c, ok := rr.(*dns.CNAME); ok {\n\t\t\towner, target := strings.ToLower(c.Hdr.Name), strings.ToLower(c.Target)\n"
             "\t\t\tif old, seen := next[owner]; seen && old != target {\n\t\t\t\tforks[owner] = true\n\t\t\t}\n\t\t\tnext[owner] = target\n\t\t}\n\t}\n"
             "\tname := strings.ToLower(q.Name)\n\tif q.Qtype != dns.TypeCNAME {\n\t\tfor hops := 0; next[name] != \"\"; hops++ {\n"
             "\t\t\tif forks[name] || hops > len(next) {\n\t\t\t\treturn false\n\t\t\t}\n\t\t\tname = next[name]\n\t\t}\n\t}\n"
             "\tfor _, rr := range m.Answer {\n\t\tif rr.Header().Rrtype == q.Qtype && strings.ToLower(rr.Header().Name) == name {\n\t\t\treturn true\n\t\t}\n\t}\n\treturn false\n}\n"),
        ],
    },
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


# Wrong fixes that start from the upstream fix (task -> name -> edits on top of it): right idea, one detail wrong.
FWD, LOOKUP, HOSTS = "plugin/forward/forward.go", "plugin/file/lookup.go", "plugin/hosts/hostsfile.go"
ON_REFERENCE: dict[str, dict[str, list[tuple[str, str, str]]]] = {
    "coredns-forward-empty-resolv": {
        # Stops at the empty file, so the upstreams listed after it are lost.
        "stops-at-the-file": [(RESOLVE, "parse.ErrNoNameservers) {\n\t\t\tcontinue", "parse.ErrNoNameservers) {\n\t\t\tbreak")],
        # Starts with no upstream at all when the empty file was the only one.
        "starts-without-upstreams": [("plugin/forward/setup.go", "return f, fmt.Errorf(\"no valid upstream addresses found\")", "return f, nil")],
    },
    "coredns-forward-pack-error-retry": {
        # Stops retrying, but still blames the server.
        "servfail": [(FWD, "return dns.RcodeFormatError, err", "return dns.RcodeServerFailure, err")],
        # Treats every failed attempt as the client's fault: no other upstream is tried after a network error.
        "every-error": [(FWD, "if errors.Is(err, proxyPkg.ErrInvalidRequest) {", "if err != nil {")],
        # Answers FORMERR, but loses the cause.
        "cause-lost": [(FWD, "return dns.RcodeFormatError, err", "return dns.RcodeFormatError, nil")],
    },
    "gobgp-same-router-id": {
        # Tells the peers apart by AS alone: two routers in one AS no longer get each other's paths.
        "as-only": [("pkg/server/peer.go", "peer.routerID() != src.ID || peer.AS() != src.AS", "peer.AS() != src.AS")],
        # Needs both to differ, so the same ID in another AS still counts as the same router.
        "both-differ": [("pkg/server/peer.go", "peer.routerID() != src.ID || peer.AS() != src.AS", "peer.routerID() != src.ID && peer.AS() != src.AS")],
    },
    "coredns-file-closer-ent-wildcard": {
        # Looks at the closest ancestor only: an empty non-terminal two labels up is missed.
        "closest-ancestor-only": [(LOOKUP, "\t\toffset, end = dns.NextLabel(name, 0)\n\t}\n\treturn false", "\t\tbreak\n\t}\n\treturn false")],
        # Counts the wildcard's own parent as a closer encloser: no wildcard applies any more.
        "parent-counts": [(LOOKUP, "if name == parent || !dns.IsSubDomain(parent, name) {", "if !dns.IsSubDomain(parent, name) {")],
        # Any existing name under the ancestor's parent counts, not one below the ancestor.
        "any-next-name": [(LOOKUP, "if x, found := tr.Next(name); found && dns.IsSubDomain(name, x.Name()) {", "if _, found := tr.Next(name); found {")],
    },
    "coredns-file-ent-wildcard": {
        # Finds the empty wildcard, but answers that the name does not exist.
        "nxdomain": [(LOOKUP, "return nil, ap.soa(do), nil, NoData", "return nil, ap.soa(do), nil, NameError")],
        # Keeps a wildcard found higher up in the zone, although the empty one is closer.
        "shallower-wins": [(LOOKUP, "} else if hasDescendant(tr, wildcard) {", "} else if wildElem == nil && hasDescendant(tr, wildcard) {")],
    },
    "coredns-forward-failover-loop": {
        # One attempt too many: the first upstream is asked again.
        "off-by-one": [(FWD, "failoverAttempts < len(f.proxies)", "failoverAttempts <= len(f.proxies)")],
        # Reports an error once every upstream has failed over, instead of passing on the last answer.
        "error-when-exhausted": [(FWD, "\t\tif tryNext {\n\t\t\tcontinue\n\t\t}\n", "\t\tif tryNext {\n\t\t\tcontinue\n\t\t}\n\t\tif failoverAttempts >= len(f.proxies) {\n\t\t\treturn dns.RcodeServerFailure, ErrNoHealthy\n\t\t}\n")],
        # Stops the loop by never failing over.
        "never-fails-over": [(FWD, "tryNext = failoverAttempts < len(f.proxies)", "tryNext = failoverAttempts > len(f.proxies)")],
        # Resets the count at the end of the list, where the old counter was reset.
        "reset-with-the-list": [(FWD, "\t\t\tfails = 0\n", "\t\t\tfails = 0\n\t\t\tfailoverAttempts = 0\n"), (FWD, "failoverAttempts < len(f.proxies)", "failoverAttempts <= len(f.proxies)")],
    },
    "coredns-forward-udp-malformed": {
        # Skips packets too short for a header, but not a malformed one for another query.
        "short-only": [(PROXY, "((ret == nil && errors.Is(err, dns.ErrShortRead)) ||\n\t\t\t\t\t(ret != nil && ret.Id != state.Req.Id))", "ret == nil && errors.Is(err, dns.ErrShortRead)")],
        # Skips a malformed reply for another query, but not a packet too short for a header.
        "other-id-only": [(PROXY, "((ret == nil && errors.Is(err, dns.ErrShortRead)) ||\n\t\t\t\t\t(ret != nil && ret.Id != state.Req.Id))", "ret != nil && ret.Id != state.Req.Id")],
        # Skips the packet, but gives up reading as well.
        "stops-reading": [(PROXY, "(ret != nil && ret.Id != state.Req.Id)) {\n\t\t\t\tcontinue", "(ret != nil && ret.Id != state.Req.Id)) {\n\t\t\t\tbreak")],
    },
    "coredns-hosts-long-line": {
        # Names the limit, at the size it already had.
        "same-limit": [(HOSTS, "const maxLineSize = 1024 * 1024", "const maxLineSize = 64 * 1024")],
        # Treats the file as unusable after a long line and serves none of it.
        "drops-the-file": [(HOSTS, "\tscanner.Buffer(nil, maxLineSize)\n", ""), (HOSTS, "\t\tlog.Errorf(\"Failed to parse hosts file %q: %v\", h.path, err)\n", "\t\tlog.Errorf(\"Failed to parse hosts file %q: %v\", h.path, err)\n\t\treturn newMap()\n")],
    },
    "coredns-hosts-oversized-log": {
        # Counts from zero.
        "line-from-zero": [(HOSTS, "src: src, line: 1}", "src: src}")],
        # Counts reads, not lines: a long line moves every number after it.
        "counts-reads": [(HOSTS, "\t\tp.line++\n\t}\n", "\t}\n\tp.line++\n")],
    },
    "coredns-ready-shutdown-lock": {
        # Lets go of the lock but never marks the server as down: it still says ready while it shuts down.
        "never-marks-down": [("plugin/ready/ready.go", "\trd.done = false\n\trd.Unlock()\n", "\trd.Unlock()\n")],
        # Marks it down only after the shutdown.
        "marks-down-late": [("plugin/ready/ready.go", "\trd.done = false\n\trd.Unlock()\n", "\trd.Unlock()\n\tdefer func() { rd.Lock(); rd.done = false; rd.Unlock() }()\n")],
    },
    "coredns-route53-lock": {
        # Copies the pointer, but holds the lock until the function returns.
        "deferred-unlock": [("plugin/route53/route53.go", "\t\thz := hostedZone.z\n\t\th.zMu.RUnlock()\n", "\t\tdefer h.zMu.RUnlock()\n\t\thz := hostedZone.z\n")],
        # Takes the lock once around the whole loop.
        "lock-around-loop": [("plugin/route53/route53.go", "\t\th.zMu.RLock()\n\t\thz := hostedZone.z\n\t\th.zMu.RUnlock()\n", "\t\thz := hostedZone.z\n"), ("plugin/route53/route53.go", "\tfor _, hostedZone := range z {\n\t\t// Only", "\th.zMu.RLock()\n\tdefer h.zMu.RUnlock()\n\tfor _, hostedZone := range z {\n\t\t// Only")],
    },
    "coredns-tsig-echo-error": {
        # Signs replies only after the check: a rejection goes out unsigned.
        "rejection-unsigned": [(TSIG, "\tw = &restoreTsigWriter{w, r, tsigRR}\n\n", ""), (TSIG, "if tsigStatus := w.TsigStatus(); tsigStatus != nil {", "tsigStatus := w.TsigStatus()\n\tif tsigStatus != nil {"), (TSIG, "\ttsigRR.Error = dns.RcodeSuccess\n\trcode, err :=", "\tw = &restoreTsigWriter{w, r, tsigRR}\n\ttsigRR.Error = dns.RcodeSuccess\n\trcode, err :=")],
        # Puts the TSIG error in the header, where NOTAUTH belongs.
        "tsig-code-in-header": [(TSIG, "resp := new(dns.Msg).SetRcode(r, dns.RcodeNotAuth)", "resp := new(dns.Msg).SetRcode(r, int(tsigRR.Error))")],
    },
    "coredns-k8s-axfr-multi-ns": {
        # Moves the close out of the loop but leaves the closing SOA in it: one per address.
        "soa-per-address": [(XFR, "\t\t\t}\n\t\t}\n\t\tch <- nsAddrs\n", "\t\t\t}\n\t\t\tch <- soa\n\t\t}\n\t\tch <- nsAddrs\n"), (XFR, "\t\tch <- soa\n\t\tclose(ch)\n\t}()", "\t\tclose(ch)\n\t}()")],
        # Sends the glue for the first address only.
        "first-glue-only": [(XFR, "\t\tch <- nsAddrs\n", "\t\tch <- nsAddrs[:1]\n")],
        # Sends each address inside the loop and the whole list after it: duplicate glue.
        "glue-twice": [(XFR, "\t\t\t}\n\t\t}\n\t\tch <- nsAddrs\n", "\t\t\t}\n\t\t\tch <- []dns.RR{nsAddr}\n\t\t}\n\t\tch <- nsAddrs\n")],
    },
    "coredns-file-zero-soa-timers": {
        # One of the three timers is still passed to NewTicker as zero.
        "not-expire": [(SECONDARY, "max(soa.Expire, 1)", "soa.Expire")],
        "not-retry": [(SECONDARY, "max(soa.Retry, 1)", "soa.Retry")],
        "not-refresh": [(SECONDARY, "max(soa.Refresh, 1)", "soa.Refresh")],
    },
    "coredns-forward-doh-host": {
        # Sets the TLS name for DoH, but the Host header stays the address.
        "tls-only": [("plugin/forward/setup.go", "\t\t\tf.proxies[i].SetDOHHost(f.tlsConfig.ServerName)\n", "")],
        # Uses the name from the address (the per-server syntax), which is empty for tls_servername.
        "name-from-address": [("plugin/forward/setup.go", "SetDOHHost(f.tlsConfig.ServerName)", "SetDOHHost(tlsServerNames[i])")],
    },
    "coredns-etcd-apex-error": {
        # Stops at the error, but the query keeps the internal name.
        "name-not-restored": [(BACKEND, "\tstate.Req.Question[0].Name = old\n\tif err == nil || !b.IsNameError(err) {\n", "\tif err != nil && !b.IsNameError(err) {\n\t\treturn services, err\n\t}\n\tstate.Req.Question[0].Name = old\n\tif err == nil {\n")],
        # Skips the fallback, and reports success with no services.
        "error-swallowed": [(BACKEND, "\tif err == nil || !b.IsNameError(err) {\n\t\treturn services, err\n", "\tif err == nil {\n\t\treturn services, nil\n\t}\n\tif !b.IsNameError(err) {\n\t\treturn nil, nil\n")],
    },
    "coredns-cache-verify-metadata-race": {
        # Detaches the context from cancellation, not from the metadata map both goroutines write to.
        "without-cancel": [("plugin/cache/handler.go", "refreshCtx := metadata.ContextWithMetadata(ctx)", "refreshCtx := context.WithoutCancel(ctx)")],
        # Gives the refresh a context with no metadata at all.
        "bare-context": [("plugin/cache/handler.go", "\trefreshCtx := metadata.ContextWithMetadata(ctx)\n\tfor label, valueFunc := range metadata.ValueFuncs(ctx) {\n\t\tmetadata.SetValueFunc(refreshCtx, label, valueFunc)\n\t}\n", "\trefreshCtx := context.Background()\n")],
    },
    "coredns-transfer-empty-batch": {
        # Ends the transfer at an empty batch: the rest of the zone is missing.
        "stops-transfer": [(TRANSFER, "\t\tif len(records) == 0 {\n\t\t\tcontinue", "\t\tif len(records) == 0 {\n\t\t\tbreak")],
        # Refuses the transfer.
        "refuses": [(TRANSFER, "\t\tif len(records) == 0 {\n\t\t\tcontinue", "\t\tif len(records) == 0 {\n\t\t\treturn dns.RcodeServerFailure, ErrNotAuthoritative")],
        # Guards the SOA check only after a first batch has been seen.
        "after-soa-only": [(TRANSFER, "\t\tif len(records) == 0 {\n", "\t\tif len(records) == 0 && soa != nil {\n")],
    },
}


def reference(task: str) -> dict[str, str]:
    """The files the upstream fix changes, with it applied."""
    app, patch = TASKS / task / "environment" / "app", TASKS / task / "solution" / "fix.patch"
    files = re.findall(r"(?m)^diff --git a/(\S+) b/", patch.read_text())
    with tempfile.TemporaryDirectory() as d:
        for f in files:
            (Path(d) / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(app / f, Path(d) / f)
        subprocess.run(["git", "apply", "--whitespace=nowarn", str(patch)], cwd=d, check=True)
        return {f: (Path(d) / f).read_text() for f in files}


def diff(app: Path, edits: list[tuple[str, str, str]], label: str, start: dict[str, str] = {}) -> str:
    """The edits as a patch against the starter; `start` holds files that begin from other text than the starter's."""
    out = []
    for f in dict.fromkeys([*start, *(e[0] for e in edits)]):
        text = (app / f).read_text()
        new = start.get(f, text)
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
    for name, edits in ON_REFERENCE.get(task, {}).items():
        (out / f"hand-{name}.patch").write_text(diff(app, edits, f"{task}/{name}", reference(task)))
        print(task, name)
    for name, edits in ALTERNATIVES.get(task, {}).items():
        (out / f"alt-{name}.patch").write_text(diff(app, edits, f"{task}/{name}"))
        print(task, "alt", name)


if __name__ == "__main__":
    for t in sys.argv[1:] or {**CONTROLS, **ON_REFERENCE, **ALTERNATIVES}:
        write(t)
