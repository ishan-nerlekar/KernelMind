transfer: an AXFR request crashes CoreDNS when a plugin yields an empty batch of records.

A plugin that serves zone transfers sends an empty batch of records on the transfer channel (it happens when a part of the zone has no records). CoreDNS panics in the transfer plugin.

Expected: empty batches are skipped; the transfer completes with the other records, starting and ending with the SOA.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
