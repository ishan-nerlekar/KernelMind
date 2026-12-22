package rewrite

import (
	"context"
	"testing"

	"github.com/coredns/coredns/plugin"
	"github.com/coredns/coredns/plugin/pkg/dnstest"
	"github.com/coredns/coredns/plugin/test"
	"github.com/coredns/coredns/request"

	"github.com/miekg/dns"
)

// Reverting the option the rule added must leave the options the upstream put in its own reply, such as an extended
// DNS error, and must not replace them with the ones from the client's query.
func TestRewriteEDNS0RevertKeepsUpstreamOptions(t *testing.T) {
	r, err := newEdns0Rule("stop", "local", "set", "0xffee", "0xabcdef", "revert")
	if err != nil {
		t.Fatal(err)
	}
	rw := Rewrite{
		Next: plugin.HandlerFunc(func(_ context.Context, w dns.ResponseWriter, r *dns.Msg) (int, error) {
			resp := new(dns.Msg)
			resp.SetReply(r)
			resp.SetEdns0(4096, false)
			resp.IsEdns0().Option = []dns.EDNS0{
				&dns.EDNS0_LOCAL{Code: 0xffee, Data: []byte{0xab, 0xcd, 0xef}},
				&dns.EDNS0_EDE{InfoCode: dns.ExtendedErrorCodeStaleAnswer},
			}
			return 0, w.WriteMsg(resp)
		}),
		RevertPolicy: NewRevertPolicy(false, false),
		Rules:        []Rule{r},
	}

	m := new(dns.Msg)
	m.SetQuestion("example.com.", dns.TypeA)
	m.SetEdns0(4096, false)
	rec := dnstest.NewRecorder(&test.ResponseWriter{})
	rw.ServeDNS(context.TODO(), request.NewScrubWriter(m, rec), m)

	o := rec.Msg.IsEdns0()
	if o == nil {
		t.Fatal("expected an OPT record in the response")
	}
	var ede bool
	for _, opt := range o.Option {
		if opt.Option() == 0xffee {
			t.Errorf("the added option was not reverted: %v", o.Option)
		}
		ede = ede || opt.Option() == dns.EDNS0EDE
	}
	if !ede {
		t.Errorf("the upstream's extended DNS error is gone: %v", o.Option)
	}
}
