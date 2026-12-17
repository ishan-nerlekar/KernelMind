forward: DNS-over-HTTPS upstreams ignore tls_servername.

```
forward . https://1.1.1.1/dns-query {
    tls_servername dns.example
}
```

The DoH requests are not sent for the configured server name dns.example, so a DoH server that serves several names, or checks the Host, answers wrong or refuses. The same option works for tls:// and quic:// upstreams.

Expected: an https:// upstream uses the tls_servername as its DoH host, as tls:// and quic:// upstreams do.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
