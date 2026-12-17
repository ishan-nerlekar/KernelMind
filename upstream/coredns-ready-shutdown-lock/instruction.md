ready: CoreDNS hangs on reload or shutdown while a readiness check is in flight.

With the ready plugin enabled, a reload (or stopping CoreDNS) sometimes never completes when a readiness probe arrives at the same moment: the shutdown waits for the probe's request, and the probe's request waits for the shutdown.

Expected: the ready server always shuts down, also while readiness requests are being served, and answers them normally otherwise.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
