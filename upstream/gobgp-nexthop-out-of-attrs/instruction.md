Keep a path's next hop out of its path attributes, and fix the next hop of MP_REACH_NLRI paths that come with a NEXT_HOP attribute.

Today a path in internal/pkg/table keeps its next hop inside its path attributes: a NEXT_HOP attribute, or an MP_REACH_NLRI attribute that ProcessMessage builds for every NLRI it receives in MP_REACH_NLRI, only to hold the next hop and that NLRI. The UPDATE packers then leave that attribute out when they group paths, and build it again.

1. RFC 4760 section 3 bug. An UPDATE can carry NLRI in MP_REACH_NLRI and a NEXT_HOP attribute (with or without NLRI in the NLRI field). "If such a message contains the NEXT_HOP attribute, the BGP speaker that receives the message SHOULD ignore this attribute." A path from MP_REACH_NLRI must take its next hop from MP_REACH_NLRI, and when it is sent on, the NEXT_HOP of the UPDATE it came in must not go with it. A path from the NLRI field of the same UPDATE uses the NEXT_HOP.

2. Design change. The next hop is no longer one of a path's own path attributes: a path never holds a NEXT_HOP or MP_REACH_NLRI attribute (looking one up returns nothing), and GetNexthop returns its next hop. The paths made from one UPDATE share their attributes. Everything that shows or sends a path builds NEXT_HOP or MP_REACH_NLRI from the next hop: GetFullPathAttrs, the API, and the UPDATE packers.

3. How a path is shown. An IPv4 unicast path with an IPv4 next hop is shown with NEXT_HOP (in GetFullPathAttrs and in the API), whichever attribute it was received in; today one received in MP_REACH_NLRI is shown with MP_REACH_NLRI. Other paths are shown as before.

Everything else, including what GoBGP sends to its peers, stays as it is.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Your change is graded with the project's own tests plus hidden tests.
