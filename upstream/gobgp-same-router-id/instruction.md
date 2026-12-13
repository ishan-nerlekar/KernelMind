Routes are not advertised to an eBGP peer that shares a router ID with another peer.

We have two eBGP peers in different ASes (AS 65001 and AS 65002). Both happen to use router ID 10.0.0.1, which is legal across ASes. Routes received from the AS 65001 peer are never sent to the AS 65002 peer (and the other way round); routes from other peers are sent to both normally.

Expected: routes from one of these peers are advertised to the other like to any other peer. Two parallel sessions to the same router must keep behaving as they do today.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
