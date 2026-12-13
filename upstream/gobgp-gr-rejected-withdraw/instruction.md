Graceful restart logs "No matching path for withdraw" for routes we never installed.

A peer restarts (graceful restart, and also with long-lived graceful restart). When its stale routes are dropped, or marked long-lived stale, GoBGP emits withdrawals for routes from that peer that had been rejected by the AS loop check and were never in the RIB, and the table logs "No matching path for withdraw" for each.

Expected: no withdrawals are produced for routes that were rejected and never installed, while those routes are still removed from the peer's Adj-RIB-In like all others.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
