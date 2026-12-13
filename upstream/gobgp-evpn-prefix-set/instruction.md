Prefix-set policy conditions never match EVPN routes.

We import EVPN routes from a peer and wanted an import policy that rejects some of them by IP: a prefix-set with 10.0.0.0/8 le 32, used in a statement with match-set-options any and action reject. Nothing is rejected. A type 5 (IP Prefix) route for 10.1.0.0/16 and a type 2 (MAC/IP) route carrying 10.1.2.3 both pass. The same prefix-set works on IPv4 unicast routes.

Expected: a type 5 route matches on the prefix it carries; a type 2 route matches on its IP address as a host prefix (/32 or /128), and a type 2 route without an IP does not match. Other EVPN route types don't match a prefix set.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
