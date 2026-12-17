cache: CoreDNS crashes with "concurrent map writes" with serve_stale verify.

With `serve_stale <duration> verify`, a verify timeout, and a plugin that sets request metadata (for example the metadata plugin), CoreDNS occasionally crashes with `fatal error: concurrent map writes` when a stale entry is served while it is being verified in the background.

Expected: the background verification never writes to the foreground request's metadata. Metadata values set for the request are still available to the verification.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
