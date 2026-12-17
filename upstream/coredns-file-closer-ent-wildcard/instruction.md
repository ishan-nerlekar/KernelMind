file: a wildcard answers names below a closer empty non-terminal.

Zone:

    example.org.             IN SOA ns.example.org. hostmaster.example.org. 1 7200 3600 1209600 3600
    example.org.             IN NS  ns.example.org.
    *.example.org.           IN A   192.0.2.1
    host.sub.example.org.    IN A   192.0.2.2

`sub.example.org.` exists only as an empty non-terminal. A query for `missing.sub.example.org. A` gets 192.0.2.1 from `*.example.org.`.

Expected (RFC 4592 2.2.1): a wildcard is the source of synthesis only when its parent is the closest encloser of the queried name. Here the closest encloser is `sub.example.org.`, so the answer is NXDOMAIN. Names directly below example.org. still match the wildcard.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
