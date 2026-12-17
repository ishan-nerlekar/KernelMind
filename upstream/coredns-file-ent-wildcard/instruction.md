file: wrong answer when a wildcard's source of synthesis is an empty non-terminal.

Zone:

    example.org.             IN SOA ns.example.org. hostmaster.example.org. 1 7200 3600 1209600 3600
    example.org.             IN NS  ns.example.org.
    x.*.lab.example.org.     IN A   192.0.2.10
    host.lab.example.org.    IN A   192.0.2.11

`*.lab.example.org.` has no records of its own; it exists only because `x.*.lab.example.org.` is below it (an empty non-terminal). RFC 4592 permits such a wildcard as a source of synthesis, so `other.lab.example.org. A` should be NODATA: NOERROR, no answer, the SOA in the authority section. CoreDNS answers it as if there were no wildcard (NXDOMAIN).

Expected: a wildcard that exists only as an empty non-terminal still covers the names below its parent that don't exist: they get NODATA. Names that do exist, and the records below the wildcard itself, are answered as before.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
