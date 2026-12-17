auto: a backup file can replace the live zone.

```
auto {
    directory /etc/coredns/zones (.*)\.zone {1}
}
```

The directory holds `example.org.zone` and an old copy `example.org.zone.bak-20260528`. The regex matches both, and both have origin example.org. CoreDNS sometimes serves the backup's data instead of the live zone, and which one it serves can change on a reload.

Expected: when several files match the same origin, the first one found in the directory walk (`example.org.zone` here) is used, on start and after every reload, and the others are skipped.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
