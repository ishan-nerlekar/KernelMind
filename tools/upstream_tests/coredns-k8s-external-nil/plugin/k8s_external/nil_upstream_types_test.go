package external

import (
	"context"
	"testing"

	"github.com/coredns/coredns/core/dnsserver"
	"github.com/coredns/coredns/plugin"
	"github.com/coredns/coredns/plugin/kubernetes"
	"github.com/coredns/coredns/plugin/pkg/dnstest"
	"github.com/coredns/coredns/plugin/pkg/upstream"
	"github.com/coredns/coredns/plugin/test"

	"github.com/miekg/dns"
)

// The upstream lookup behind a CNAME can come back empty for every query type, not only A.
// nilFor 0 leaves every lookup without a reply, otherwise only lookups of that type.
func TestExternalNilUpstreamResponseEveryType(t *testing.T) {
	for _, tc := range []struct{ qtype, nilFor uint16 }{
		{dns.TypeAAAA, 0},
		{dns.TypeSRV, dns.TypeA},
		{dns.TypeSRV, dns.TypeAAAA},
	} {
		t.Run(dns.TypeToString[tc.qtype]+" nil for "+dns.TypeToString[tc.nilFor], func(t *testing.T) {
			k := kubernetes.New([]string{"cluster.local."})
			k.Namespaces = map[string]struct{}{"testns": {}}
			k.APIConn = &external{}

			cfg := &dnsserver.Config{Zone: ".", Plugin: []plugin.Plugin{
				func(plugin.Handler) plugin.Handler {
					return plugin.HandlerFunc(func(_ context.Context, w dns.ResponseWriter, r *dns.Msg) (int, error) {
						if tc.nilFor != 0 && r.Question[0].Qtype != tc.nilFor {
							m := new(dns.Msg)
							m.SetReply(r)
							w.WriteMsg(m)
						}
						return dns.RcodeSuccess, nil
					})
				},
			}}
			srv, err := dnsserver.NewServer("", []*dnsserver.Config{cfg})
			if err != nil {
				t.Fatal(err)
			}
			ctx := context.WithValue(context.Background(), dnsserver.Key{}, srv)

			e := New()
			e.Zones = []string{"example.com."}
			e.Next = test.NextHandler(dns.RcodeSuccess, nil)
			e.externalFunc = k.External
			e.externalAddrFunc = externalAddress
			e.externalSerialFunc = externalSerial
			e.upstream = upstream.New()

			m := new(dns.Msg)
			m.SetQuestion("svc12.testns.example.com.", tc.qtype)
			w := dnstest.NewRecorder(&test.ResponseWriter{})
			if _, err := e.ServeDNS(ctx, w, m); err != nil {
				t.Fatalf("expected no error, got %v", err)
			}
			if w.Msg == nil || len(w.Msg.Answer) == 0 {
				t.Fatalf("expected the CNAME or SRV record itself in the answer, got %v", w.Msg)
			}
		})
	}
}
