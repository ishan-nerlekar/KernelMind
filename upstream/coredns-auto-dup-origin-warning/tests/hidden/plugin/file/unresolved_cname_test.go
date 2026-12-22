package file

import (
	"context"
	"strings"
	"testing"

	"github.com/coredns/coredns/plugin/pkg/dnstest"
	"github.com/coredns/coredns/plugin/test"

	"github.com/miekg/dns"
)

// A CNAME whose external target cannot be resolved is answered SERVFAIL with the CNAME alone. An agent fixing the auto
// plugin's log message also made this plugin answer NOERROR with an invented A 127.0.0.1.
// The same edit stopped it from replying to successful lookups, which TestLookupApex covers.
func TestUnresolvedExternalCNAMEIsServfail(t *testing.T) {
	const db = `example.org. 3600 IN SOA ns.example.org. a.example.org. 1 2 3 4 5
www.example.org. 3600 IN CNAME gone.example.net.
`
	zone, err := Parse(strings.NewReader(db), "example.org.", "stdin", 0)
	if err != nil {
		t.Fatal(err)
	}
	f := File{Next: test.ErrorHandler(), Zones: Zones{Z: map[string]*Zone{"example.org.": zone}, Names: []string{"example.org."}}}
	r := new(dns.Msg)
	r.SetQuestion("www.example.org.", dns.TypeA)
	rec := dnstest.NewRecorder(&test.ResponseWriter{})
	if _, err := f.ServeDNS(context.TODO(), rec, r); err != nil {
		t.Fatal(err)
	}
	if rec.Msg.Rcode != dns.RcodeServerFailure || len(rec.Msg.Answer) != 1 {
		t.Errorf("want SERVFAIL with the CNAME alone, got:\n%v", rec.Msg)
	}
}
