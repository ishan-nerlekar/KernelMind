package server

import (
	"context"
	"log/slog"
	"net"
	"net/netip"
	"testing"
	"time"

	"github.com/osrg/gobgp/v4/internal/pkg/table"
	"github.com/osrg/gobgp/v4/pkg/packet/bgp"
	"github.com/osrg/gobgp/v4/pkg/packet/rtr"
)

// A session that keeps flapping before End of Data must not keep stale ROAs past one lifetime from the
// first disconnect.
func TestROAManagerFlappingSessionStillExpires(t *testing.T) {
	// A canceled context keeps tryConnect from dialing.
	ctx, cancel := context.WithCancel(context.Background())
	cancel()

	rt := table.NewROATable(slog.Default())
	serverKey := net.JoinHostPort("192.0.2.1", "323")
	eventCh := make(chan *roaEvent)
	client := &roaClient{host: serverKey, eventCh: eventCh, lifetime: 2, ctx: ctx}
	m := &roaManager{
		clientMap: map[string]*roaClient{serverKey: client},
		table:     rt,
		logger:    slog.Default(),
	}
	recv := func(msg rtr.RTRMessage) {
		data, err := msg.Serialize()
		if err != nil {
			t.Fatal(err)
		}
		m.handleRTRMsg(client, &client.state, data)
	}
	disconnect := func() {
		m.HandleROAEvent(&roaEvent{EventType: roaDisconnected, Src: serverKey})
	}
	records := func() uint32 {
		r, _ := rt.Info(bgp.RF_IPv4_UC)
		return r[serverKey]
	}

	recv(rtr.NewRTRCacheResponse(1))
	recv(rtr.NewRTRIPPrefix(netip.MustParseAddr("10.0.0.0"), 24, 24, 65000, 1))
	recv(rtr.NewRTREndOfData(1, 1))
	if got := records(); got != 1 {
		t.Fatalf("expected the ROA to be loaded, got %d", got)
	}

	// Drops, comes back and drops again 1.5 s later, never reaching End of Data. The ROAs are stale
	// from the first drop, so they go 2 s after it, not 2 s after the second drop.
	first := time.Now()
	disconnect()
	time.Sleep(1500 * time.Millisecond)
	disconnect()
	select {
	case ev := <-eventCh:
		m.HandleROAEvent(ev)
	case <-time.After(time.Until(first.Add(2700 * time.Millisecond))):
		t.Fatal("the stale ROAs outlived the lifetime from the first disconnect")
	}
	if got := records(); got != 0 {
		t.Fatalf("expected the stale ROAs to be deleted, got %d", got)
	}
}
