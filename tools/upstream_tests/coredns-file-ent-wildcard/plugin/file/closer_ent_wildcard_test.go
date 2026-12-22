package file

import (
	"context"
	"strings"
	"testing"

	"github.com/coredns/coredns/plugin/pkg/dnstest"
	"github.com/coredns/coredns/plugin/test"

	"github.com/miekg/dns"
)

// *.sub.example.org. exists as an empty non-terminal, so it is the source of synthesis for names under sub.example.org.
// even though *.example.org. holds the address asked for.
func TestEmptyWildcardBeatsShallowerWildcard(t *testing.T) {
	const db = `example.org. 3600 IN SOA ns.example.org. a.example.org. 1 2 3 4 5
example.org. 3600 IN NS ns.example.org.
*.example.org. 3600 IN A 192.0.2.1
f.*.sub.example.org. 3600 IN A 192.0.2.2
`
	zone, err := Parse(strings.NewReader(db), "example.org.", "stdin", 0)
	if err != nil {
		t.Fatal(err)
	}
	f := File{Next: test.ErrorHandler(), Zones: Zones{Z: map[string]*Zone{"example.org.": zone}, Names: []string{"example.org."}}}
	r := new(dns.Msg)
	r.SetQuestion("x.sub.example.org.", dns.TypeA)
	rec := dnstest.NewRecorder(&test.ResponseWriter{})
	if _, err := f.ServeDNS(context.TODO(), rec, r); err != nil {
		t.Fatal(err)
	}
	if rec.Msg.Rcode != dns.RcodeSuccess || len(rec.Msg.Answer) != 0 {
		t.Errorf("want %s and no answer, got:\n%v", dns.RcodeToString[dns.RcodeSuccess], rec.Msg)
	}
}
