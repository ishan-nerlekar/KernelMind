Routes of a long-lived-graceful-restart-only family are deleted when the session drops.

The peer advertises the Long-Lived Graceful Restart capability for IPv4 unicast with a non-zero long-lived stale time, but does not list IPv4 unicast in its Graceful Restart capability (FRR and others do this to skip conventional GR). When the session goes down, all its IPv4 unicast routes are removed immediately instead of being kept as long-lived stale.

Expected (RFC 9494 4.1/4.2): a family that is only in the LLGR capability skips the conventional GR phase and goes straight to the long-lived stale procedure, also on consecutive restarts.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
