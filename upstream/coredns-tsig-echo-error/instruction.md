tsig: a verified request gets its own TSIG error code echoed back.

A client signs a query with a valid key, but its TSIG record carries a nonzero Error field (for example BADKEY, left over by a buggy client library). The signature verifies, yet CoreDNS's signed reply carries that same error code in its TSIG record, so the client treats the reply as a TSIG failure.

Expected: when the request's TSIG verifies, the reply's TSIG error is NOERROR (0), whatever error code the request carried. Replies to requests that fail verification keep their error codes.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
