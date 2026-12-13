With multipath enabled, long-lived stale routes are used together with fresh ones.

A prefix is learned from two peers. One peer goes down and its routes are kept as long-lived stale (LLGR_STALE community attached). The fresh route from the other peer correctly becomes the best path, but the stale route is still grouped with it in the multipath (ECMP) set, so traffic is still split towards the peer that is down.

Expected: a stale path is never in the same multipath set as a non-stale best path.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
