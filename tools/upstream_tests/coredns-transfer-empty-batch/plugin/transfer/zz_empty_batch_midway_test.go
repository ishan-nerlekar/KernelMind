package transfer

import (
	"context"
	"testing"

	"github.com/coredns/coredns/plugin/pkg/dnstest"
	"github.com/coredns/coredns/plugin/test"

	"github.com/miekg/dns"
)

type midwayEmptyBatchTransferer struct{}

func (midwayEmptyBatchTransferer) Transfer(zone string, _ uint32) (<-chan []dns.RR, error) {
	ch := make(chan []dns.RR, 5)
	soa := []dns.RR{test.SOA(zone + " 100 IN SOA ns.dns." + zone + " hostmaster." + zone + " 1 7200 1800 86400 100")}
	ch <- soa
	ch <- []dns.RR{test.NS(zone + " 100 IN NS ns.dns." + zone)}
	ch <- []dns.RR{}
	ch <- []dns.RR{test.A("ns.dns." + zone + " 100 IN A 1.2.3.4")}
	ch <- soa
	close(ch)
	return ch, nil
}

// An empty batch between records must be skipped, not end the transfer: a truncated zone is worse than a crash.
func TestTransferContinuesAfterEmptyBatch(t *testing.T) {
	tr := &Transfer{
		Transferers: []Transferer{midwayEmptyBatchTransferer{}},
		xfrs:        []*xfr{{Zones: []string{"example.org."}, to: []string{"*"}}},
	}
	req := new(dns.Msg)
	req.SetAxfr("example.org.")
	w := dnstest.NewMultiRecorder(&test.ResponseWriter{TCP: true})

	if _, err := tr.ServeDNS(context.Background(), w, req); err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	validateAXFRResponse(t, w)
}
