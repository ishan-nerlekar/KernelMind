cache: serve_stale with verify sends a verification query for every stale hit.

With `serve_stale <duration> verify` and a verify timeout, while an expired entry is being verified, every further query for that name starts its own upstream verification instead of waiting for the one in flight. Under load the upstream gets one query per client query for each stale name.

Expected: concurrent stale hits for the same entry share the one verification in flight, as they already do when a failure recheck interval is set.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
