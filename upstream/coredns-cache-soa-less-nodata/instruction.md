cache: an incomplete CNAME answer from upstream is cached and replayed.

Querying `www.example.com. A` through a forwarder sometimes returns NOERROR with only a CNAME chain that ends at a name with no A record in the answer, and no SOA in the authority section (an incomplete recursion result). CoreDNS caches this and keeps returning the non-answer to every client until the CNAME's TTL runs out.

Expected (RFC 2308 section 5): a NODATA-style response without an SOA, including a CNAME chain that does not end in a record of the queried type, is not cached. A chain that loops, or a name with two different CNAME targets, has no end and is not cached either. Complete answers and ANY queries are cached as before.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
