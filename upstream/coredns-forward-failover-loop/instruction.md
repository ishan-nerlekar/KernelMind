forward: failover_rcode retries the same upstreams until the query times out.

```
forward . 10.0.0.1 10.0.0.2 {
    failover SERVFAIL
}
```

When every upstream answers SERVFAIL, CoreDNS keeps trying them again and again instead of stopping after it tried each one once, and the client waits until the overall timeout.

Expected: with failover, each upstream is tried at most once per query; when all of them return a failover rcode, the last response (SERVFAIL here) is returned to the client.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
