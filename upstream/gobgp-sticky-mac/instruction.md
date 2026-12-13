A static (sticky) EVPN MAC is removed by a peer's advertisement.

We add a MAC/IP route through the API with the MAC Mobility extended community marked static (sticky, sequence 0), for our gateway MAC. An iBGP EVPN peer then advertises the same MAC on another ESI with sequence 1. GoBGP withdraws our local static route and installs the peer's. When the peer withdraws its route, we're left with no route for the MAC at all. The other order fails too: if the peer already advertises the MAC with sequence 1, adding our static route through the API is refused with "invalid MAC mobility sequence number".

Expected (RFC 7432 15.2): a MAC advertised as static is not subject to MAC moves; a remote advertisement must not withdraw the local sticky route, and a static route can be added with sequence 0 whatever sequence numbers other routes for the MAC carry.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
