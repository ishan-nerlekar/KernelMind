dns64 accepts prefix lengths that RFC 6052 does not define.

`dns64 2001:db8::/72` (also /80 and /88, in the short form or as `prefix` in a block) loads without an error, and the synthesized AAAA records are wrong for those lengths.

Expected: only the prefix lengths RFC 6052 defines are accepted: /32, /40, /48, /56, /64 and /96. Any other length is a setup error.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
