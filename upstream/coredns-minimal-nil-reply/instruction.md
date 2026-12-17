minimal: panic when the next plugin writes no reply.

With the minimal plugin enabled, a query for which the next plugin returns without writing any reply (it happens during cache prefetch) makes CoreDNS panic with a nil pointer dereference in minimal.

Expected: minimal returns the next plugin's rcode with no error and writes nothing when there is no reply. No panic.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
