cache: CoreDNS crashes on a NOERROR response with no question section.

An upstream (or a plugin behind the cache during prefetch) returns a NOERROR message whose question section is empty. CoreDNS panics in the cache plugin, where it computes the cache key, and the server goes down.

Expected: such a response is reported as not cacheable (log a warning) and CoreDNS keeps running.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
