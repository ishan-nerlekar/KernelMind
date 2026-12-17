kubernetes: AXFR of the cluster zone panics when CoreDNS has several NS addresses.

With `transfer to *` on the kubernetes plugin, an AXFR of the cluster zone works when CoreDNS runs as one pod. With two or more CoreDNS endpoints (several NS addresses), the transfer crashes CoreDNS (send on a closed channel), or the client gets services more than once and an SOA in the middle.

Expected: one transfer: the SOA, the NS records and their addresses, every service once, and the SOA at the end, however many NS addresses there are.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
