file: a secondary zone with zero SOA timers crashes CoreDNS.

A secondary zone's primary publishes an SOA with refresh, retry or expire set to 0. When the zone is transferred in, CoreDNS panics in the file plugin's update loop ("non-positive interval for NewTicker").

Expected: zero SOA timers don't crash the update loop; they are treated as the smallest usable interval.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
