forward: a resolv.conf with no nameserver lines makes CoreDNS refuse to start.

```
forward . /etc/coredns/extra-resolv.conf 1.1.1.1
```

`extra-resolv.conf` exists but has only commented-out nameserver lines. CoreDNS fails at startup with `not an IP address or file`. Older versions skipped such a file and used the other upstreams.

Expected: an existing file with no nameservers is skipped and the remaining upstreams are used (1.1.1.1 here). If no upstream is left at all, setup still fails with "no valid upstream addresses found". A missing file or an invalid address is still an error, and the error message keeps the underlying cause.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
