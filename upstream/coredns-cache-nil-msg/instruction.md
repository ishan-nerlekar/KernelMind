cache: panic when a plugin behind the cache writes a nil reply.

During prefetch (or a normal miss), a plugin behind the cache calls WriteMsg with a nil message and CoreDNS panics inside the cache plugin's response writer.

Expected: the cache's response writer returns an error for a nil message instead of panicking.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
