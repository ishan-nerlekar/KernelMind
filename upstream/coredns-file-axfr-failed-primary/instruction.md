file: records from a failed zone transfer leak into the zone.

A secondary zone has several primaries (`transfer from` with more than one address). The first primary's AXFR sends some records and then fails partway; CoreDNS moves on to the next primary, which transfers the zone completely. The zone CoreDNS then serves contains the records of the good primary plus the records the failed transfer had already delivered.

Expected: each primary's transfer starts from an empty zone; only a transfer that completed is published.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
