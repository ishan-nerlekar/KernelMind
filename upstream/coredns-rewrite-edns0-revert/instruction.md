rewrite: an EDNS0 rewrite with `revert` leaks into the reply, and the client's own options are lost.

    rewrite stop edns0 local set 0xffee 0xabcdef revert

The client sends a query with an EDNS0 COOKIE option. The reply it gets back carries the local option 0xffee that the rewrite added for the upstream side, and the client's COOKIE option is gone. This shows up when the reply goes through the server's normal response writer (which scrubs the reply against the original request).

Expected: with `revert`, the option the rewrite added does not appear in the reply, and the client's COOKIE is kept. Options the upstream itself put in its reply, such as an extended DNS error, still reach the client. The next plugin still sees the rewritten request.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
