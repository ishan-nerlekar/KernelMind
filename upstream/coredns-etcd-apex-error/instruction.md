etcd: a failing etcd lookup for the zone apex is hidden by a second, expensive lookup.

An A or AAAA query for a zone's own name first looks up `apex.dns.<zone>` in etcd, and only if that entry doesn't exist falls back to the zone's root prefix. When the first lookup fails for another reason (etcd timeout, connection error), CoreDNS still runs the fallback, which on a large zone scans the whole zone subtree, and the original error is lost.

Expected: fall back to the zone root only when the apex entry does not exist (a name error). Any other backend error is returned as is. In every case the query name is restored before returning.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
