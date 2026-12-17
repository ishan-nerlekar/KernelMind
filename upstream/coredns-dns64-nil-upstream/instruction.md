dns64: panic when the A-record re-lookup returns no reply.

To synthesize AAAA records, dns64 looks up the A records through the upstream. When that lookup returns no message and no error, CoreDNS panics with a nil pointer dereference in dns64.

Expected: dns64 returns an error for that query instead of panicking.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
