All ROAs from an RPKI cache disappear while the session to the cache is up.

The connection to our RPKI cache flapped twice in a row: it dropped, reconnected, dropped again before End of Data, then reconnected and finished its reload (End of Data received, ROAs present). About one ROA lifetime after the first drop, GoBGP logged "Deleting all ROAs due to timeout" and removed every ROA of the cache although the session was healthy. The ROAs don't come back until the next full reset, so routes that were invalid become not-found and our reject-invalid policy accepts them.

Expected: ROAs of a cache that has completed a reload are not deleted by a timer from an earlier disconnect. A flapping session must still not keep stale ROAs forever.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
