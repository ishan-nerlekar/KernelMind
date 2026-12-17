package server

import (
	"context"
	"net/netip"
	"testing"
	"time"

	"github.com/stretchr/testify/require"

	"github.com/osrg/gobgp/v4/api"
	"github.com/osrg/gobgp/v4/internal/pkg/table"
	"github.com/osrg/gobgp/v4/pkg/packet/bgp"
)

// RFC 4684: a membership is {origin AS, route target}. While a second origin AS still holds the RT, the
// peer stays interested: withdrawing the first membership sends no VPN withdrawals. The last one does.
func TestRTCMembershipOtherOriginKeepsRT(t *testing.T) {
	s := NewBgpServer()
	go s.Serve()
	require.NoError(t, s.StartBgp(context.Background(), &api.StartBgpRequest{
		Global: &api.Global{Asn: 65001, RouterId: "1.1.1.1", ListenPort: -1},
	}))

	p := newPeerandInfo(t, 65001, 65002, "10.0.0.1", s.globalRib)
	p.fsm.state.Store(bgp.BGP_FSM_ESTABLISHED)
	p.fsm.familyMap.Store(map[bgp.Family]bgp.BGPAddPathMode{
		bgp.RF_RTC_UC:   bgp.BGP_ADD_PATH_NONE,
		bgp.RF_IPv4_VPN: bgp.BGP_ADD_PATH_NONE,
	})
	t.Cleanup(func() {
		cleanInfiniteChannel(p.fsm.outgoingCh)
		require.NoError(t, s.StopBgp(context.Background(), &api.StopBgpRequest{}))
	})

	rd, rt, err := parseRDRT("65001:100")
	require.NoError(t, err)
	vpnNlri, err := bgp.NewLabeledVPNIPAddrPrefix(netip.MustParsePrefix("192.0.2.0/24"), *bgp.NewMPLSLabelStack(100), rd)
	require.NoError(t, err)
	nh, err := bgp.NewPathAttributeNextHop(netip.MustParseAddr("192.0.2.254"))
	require.NoError(t, err)
	vpnPath := table.NewPath(bgp.RF_IPv4_VPN, nil, bgp.PathNLRI{NLRI: vpnNlri}, false, []bgp.PathAttributeInterface{
		bgp.NewPathAttributeOrigin(0), nh, bgp.NewPathAttributeExtendedCommunities([]bgp.ExtendedCommunityInterface{rt}),
	}, time.Now(), false)
	require.NotEmpty(t, s.globalRib.Update(vpnPath))

	membership := func(originAS uint32) *table.Path {
		path := table.NewPath(bgp.RF_RTC_UC, p.peerInfo.Load(), bgp.PathNLRI{
			NLRI: bgp.NewRouteTargetMembershipNLRI(originAS, rt),
		}, false, []bgp.PathAttributeInterface{bgp.NewPathAttributeOrigin(0), nh}, time.Now(), false)
		require.NotNil(t, path)
		return path
	}
	requireOutgoing := func(withdraw bool) {
		t.Helper()
		select {
		case o := <-p.fsm.outgoingCh.Out():
			msg, ok := o.(*fsmOutgoingMsg)
			require.True(t, ok)
			require.Len(t, msg.Paths, 1)
			require.Equal(t, withdraw, msg.Paths[0].IsWithdraw)
			require.Equal(t, "65001:100:192.0.2.0/24", msg.Paths[0].GetPrefix())
		case <-time.After(time.Second):
			t.Fatal("timed out waiting for RTC-triggered VPN paths")
		}
	}
	requireNoOutgoing := func(what string) {
		t.Helper()
		select {
		case o := <-p.fsm.outgoingCh.Out():
			t.Fatalf("%s: unexpected outbound paths %#v", what, o)
		case <-time.After(100 * time.Millisecond):
		}
	}

	a, b := membership(65001), membership(65002)
	s.processRTCMembership(p, a)
	requireOutgoing(false)
	s.processRTCMembership(p, b)
	requireNoOutgoing("second origin AS for a known RT")

	s.processRTCMembership(p, a.Clone(true))
	requireNoOutgoing("withdrawal while another origin AS holds the RT")

	s.processRTCMembership(p, b.Clone(true))
	requireOutgoing(true)
}
