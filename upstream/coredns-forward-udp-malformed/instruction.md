forward: one bad UDP datagram from upstream makes the query fail although a good reply follows.

Over UDP, an upstream (or something spoofing it) sends a truncated, unparsable datagram, or a reply with the wrong message ID, and then the real reply well within the read timeout. CoreDNS gives up on the bad datagram and the client gets SERVFAIL (or the query is retried) instead of the valid answer.

Expected: over UDP, a datagram that is too short to parse or carries a different message ID is ignored, and CoreDNS keeps waiting for the real reply until the existing read deadline.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
