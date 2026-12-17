k8s_external: panic when resolving a CNAME-hosted service.

For a LoadBalancer service whose external address is a host name (a CNAME), k8s_external looks the target up through the server's own plugin chain. When that lookup produces no reply at all (for example acl `drop` matches it), CoreDNS panics with a nil pointer dereference in k8s_external. The same happens for A, AAAA and SRV queries.

Expected: a lookup that returns no reply is treated like a failed lookup: no panic, the answer just lacks those records.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
