package cache

import (
	"context"
	"testing"
	"time"

	"github.com/coredns/coredns/plugin"
	"github.com/coredns/coredns/plugin/pkg/dnstest"
	"github.com/coredns/coredns/plugin/test"

	"github.com/miekg/dns"
)

// Without a verify timeout, verify means what the README says: check the source before sending an expired entry. A
// second client must not get the expired entry just because another client's check is still running.
func TestServeStaleVerifyWithoutTimeoutChecksBeforeServingStale(t *testing.T) {
	clock := newStaleRecheckClock()
	c := New()
	c.now = clock.Now
	c.minpttl = 0
	c.staleUpTo = time.Hour
	c.verifyStale = true
	c.Next = ttlBackend(1)

	req := new(dns.Msg)
	req.SetQuestion("cached.org.", dns.TypeA)
	serveStaleRecheckRequest(t, c, req)
	clock.Set(2 * time.Second)

	started, release := make(chan struct{}, 2), make(chan struct{})
	c.Next = plugin.HandlerFunc(func(_ context.Context, w dns.ResponseWriter, r *dns.Msg) (int, error) {
		started <- struct{}{}
		<-release
		m := new(dns.Msg)
		m.SetReply(r)
		m.Response, m.RecursionAvailable = true, true
		m.Answer = []dns.RR{test.A("cached.org. 60 IN A 127.0.0.99")}
		w.WriteMsg(m)
		return dns.RcodeSuccess, nil
	})

	answers := make(chan string, 2)
	ask := func() {
		rec := dnstest.NewRecorder(&test.ResponseWriter{})
		c.ServeDNS(context.Background(), rec, req.Copy())
		if rec.Msg == nil || len(rec.Msg.Answer) != 1 {
			answers <- "no answer"
			return
		}
		answers <- rec.Msg.Answer[0].(*dns.A).A.String()
	}
	go ask()
	waitForStaleSignal(t, started, "first verify did not start")
	go ask()
	select {
	case got := <-answers:
		t.Errorf("second client was answered %s while the source was still being checked", got)
		close(release)
		<-answers
		return
	case <-time.After(200 * time.Millisecond):
	}
	close(release)
	for range 2 {
		if got := <-answers; got != "127.0.0.99" {
			t.Errorf("expected the fresh answer 127.0.0.99, got %s", got)
		}
	}
}
