route53: one slow upstream lookup stalls every query to the plugin.

A record in a Route 53 hosted zone is a CNAME to a name outside the zone, so CoreDNS resolves the target through its upstream. When that upstream lookup hangs, queries for unrelated names and zones served by route53 hang too, as soon as the periodic zone refresh runs. After a panic in a lookup, route53 stops answering entirely until CoreDNS restarts.

Expected: a slow or failing lookup for one name never blocks route53's other queries or its zone refresh.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
