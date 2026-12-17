forward: DoH health checks ignore the configured TLS settings.

```
forward . https://10.0.0.53/dns-query {
    tls ca.pem
    tls_servername dns.example
}
```

Queries work, but the health checks for the DoH upstream use a default TLS configuration: no custom CA and no server name. Against a server with a private CA they fail, and the upstream is marked down.

Expected: health checks of an https:// upstream use the same TLS configuration (CA, server name) as its queries, as they do for tls:// upstreams.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
