Routes end up with LLGR_STALE twice.

When a peer's routes enter long-lived stale, GoBGP attaches the LLGR_STALE community. A route that already carries LLGR_STALE (the peer sent it that way, or it was already stale from an earlier restart) gets a second copy, and that route is re-propagated although it didn't change.

Expected: a route that already has LLGR_STALE is left as it is and not re-announced. Routes with NO_LLGR are still removed, even if they also carry LLGR_STALE.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
