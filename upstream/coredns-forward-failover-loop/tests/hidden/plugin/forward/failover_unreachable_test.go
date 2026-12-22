package forward

import (
	"context"
	"fmt"
	"net"
	"sync/atomic"
	"testing"
	"time"

	"github.com/coredns/caddy"
	"github.com/coredns/coredns/plugin/pkg/dnstest"
	"github.com/coredns/coredns/plugin/test"

	"github.com/miekg/dns"
)

// One upstream is unreachable and the other answers with the failover rcode. The list is walked again after the
// connection error, so a count that restarts with the list never reaches its limit and the query loops to the timeout.
func TestForwardFailoverStopsWithAnUnreachableUpstream(t *testing.T) {
	closed, err := net.ListenPacket("udp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	unreachable := closed.LocalAddr().String()
	closed.Close()

	var asked atomic.Int32
	s := dnstest.NewMultipleServer(func(w dns.ResponseWriter, r *dns.Msg) {
		asked.Add(1)
		m := new(dns.Msg)
		m.SetRcode(r, dns.RcodeServerFailure)
		w.WriteMsg(m)
	})
	defer s.Close()

	fs, err := parseForward(caddy.NewTestController("dns", fmt.Sprintf(`forward . %s %s {
		policy sequential
		max_fails 0
		failover SERVFAIL
	}`, unreachable, s.Addr)))
	if err != nil {
		t.Fatal(err)
	}
	f := fs[0]
	if err := f.OnStartup(); err != nil {
		t.Fatal(err)
	}
	defer f.OnShutdown()

	req := new(dns.Msg)
	req.SetQuestion("example.org.", dns.TypeA)
	rec := dnstest.NewRecorder(&test.ResponseWriter{})
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	defer cancel()
	if _, err := f.ServeDNS(ctx, rec, req); err != nil {
		t.Errorf("expected the SERVFAIL response, got error: %v", err)
	}
	// Two upstreams, so at most two answers with the failover rcode, whichever way a fix counts.
	if got := asked.Load(); got < 1 || got > 2 {
		t.Errorf("expected the reachable upstream to be asked once or twice, got %d", got)
	}
}
