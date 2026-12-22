package file

import (
	"testing"
	"time"

	"github.com/coredns/coredns/plugin/pkg/dnstest"
	"github.com/coredns/coredns/plugin/test"
	"github.com/coredns/coredns/plugin/transfer"
)

// A secondary zone must still transfer again when its refresh timer fires and the primary has a newer serial.
// An agent's fix for the leaked records dropped the refresh case from the update loop and passed every other test.
func TestSecondaryRefreshStillTransfers(t *testing.T) {
	primary := soa{serial: 2}
	s := dnstest.NewServer(primary.Handler)
	defer s.Close()

	z := NewZone(testZone, "test")
	z.origin = testZone
	z.TransferFrom = []string{s.Addr}
	z.SOA = test.SOA(testZone + " IN SOA bla. bla. 1 1 3600 3600 0")

	transferred := make(chan struct{}, 1)
	shutdown := make(chan bool)
	done := make(chan struct{})
	go func() {
		defer close(done)
		z.UpdateWithTransfer(shutdown, nil, func(z *Zone, _ *transfer.Transfer) error {
			select {
			case transferred <- struct{}{}:
			default:
			}
			return nil
		})
	}()
	select {
	case <-transferred:
	case <-time.After(20 * time.Second): // refresh 1 s + up to 5 s of jitter
		t.Error("the refresh timer never led to a transfer")
	}
	close(shutdown)
	<-done
}
