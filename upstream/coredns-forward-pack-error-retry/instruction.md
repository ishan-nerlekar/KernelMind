forward: a query that can't be packed is retried as if the upstream had failed.

A client query that CoreDNS cannot serialize again (for example a TXT record in the additional section with a string longer than 255 bytes) is sent to the upstreams over and over until the attempts run out, and the client finally gets SERVFAIL. Every attempt fails locally the same way; no upstream is involved.

Expected: a request that can't be packed is answered FORMERR after at most one attempt, with the packing error returned, and is not retried on other upstreams or connections.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
