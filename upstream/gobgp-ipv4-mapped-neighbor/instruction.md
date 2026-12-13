A neighbor configured with an IPv4-mapped IPv6 address never comes up from its side.

We configured a neighbor as ::ffff:192.0.2.2. When 192.0.2.2 connects to us, the connection is dropped as coming from an unknown peer. The MRT dump for this peer also shows the peer address and local address in different address families.

Expected: ::ffff:192.0.2.2 and 192.0.2.2 name the same IPv4 peer; the neighbor's state, watch events and incoming connections use the plain IPv4 form. The configured spelling can stay as written in the configuration.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
