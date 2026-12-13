Consecutive restarts during long-lived stale re-announce old stale routes.

A peer restarts while some of its routes are still long-lived stale from an earlier restart. When the session ends the second time, the routes that were already stale are cloned, marked stale again and propagated to our other peers once more, together with the routes from the session that just ended.

Expected: routes that are already stale are left alone (they were propagated when they were first marked); only the newly stale routes are propagated.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
