package server

import (
	"net/netip"
	"testing"
	"time"

	"github.com/osrg/gobgp/v4/internal/pkg/table"
	"github.com/osrg/gobgp/v4/pkg/config/oc"
	"github.com/osrg/gobgp/v4/pkg/packet/bgp"
	"github.com/stretchr/testify/assert"
)

// Two sessions to one router (same AS, same router ID) are one source: when its path replaces another router's as best,
// both sessions must get a withdrawal, or the route sticks on one of them (the case described in
// filterPathFromSourcePeer). A second router in the same AS, with its own router ID, is another source.
func TestFilterpathParallelSessionsAreOneSource(t *testing.T) {
	rib := table.NewTableManager(logger, []bgp.Family{bgp.RF_IPv4_UC}, oc.RouteSelectionOptionsConfig{}, oc.UseMultiplePathsConfig{})
	withID := func(as uint32, addr, id string) *peer {
		p := newPeerandInfo(t, 65000, as, addr, rib)
		conf := p.fsm.pConf.ReadCopy()
		conf.State.RemoteRouterId = netip.MustParseAddr(id)
		p.fsm.pConf.Update(&conf)
		info := *p.peerInfo.Load()
		info.ID = netip.MustParseAddr(id)
		p.peerInfo.Store(&info)
		return p
	}
	b1, b2 := withID(65001, "192.168.0.1", "10.0.0.1"), withID(65001, "192.168.0.2", "10.0.0.1")
	other := withID(65001, "192.168.0.3", "10.0.0.3")
	c := withID(65002, "192.168.0.4", "10.0.0.4")

	nlri, _ := bgp.NewIPAddrPrefix(netip.MustParsePrefix("10.10.10.0/24"))
	path := func(p *peer, as uint32) *table.Path {
		attrs := []bgp.PathAttributeInterface{bgp.NewPathAttributeAsPath([]bgp.AsPathParamInterface{bgp.NewAs4PathParam(2, []uint32{as})})}
		return table.NewPath(bgp.RF_IPv4_UC, p.peerInfo.Load(), bgp.PathNLRI{NLRI: nlri}, false, attrs, time.Now(), false)
	}
	// AS 64999 in front, so that AS loop detection does not decide the outcome.
	fromB1, fromC := path(b1, 64999), path(c, 65002)

	for _, session := range []*peer{b1, b2} {
		got := session.filterPathFromSourcePeer(fromB1, fromC)
		if assert.NotNil(t, got, "session %s", session.ID()) {
			assert.True(t, got.IsWithdraw, "session %s must get a withdrawal", session.ID())
		}
	}
	assert.Equal(t, fromB1, other.filterPathFromSourcePeer(fromB1, fromC))
}
