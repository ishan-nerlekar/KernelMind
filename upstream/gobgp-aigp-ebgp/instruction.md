AIGP leaks across eBGP sessions.

A transit peer (eBGP, not a confederation member) sends us routes carrying the AIGP attribute. GoBGP passes the attribute on to our iBGP peers, and a router there with AIGP enabled now prefers those routes over ones with a shorter AS_PATH. In the other direction, AIGP on routes we learn over iBGP, or set on a local route, is sent to our external peers.

GoBGP has no per-session AIGP setting. Per RFC 7311 it should behave as the default: AIGP enabled on iBGP and confederation-eBGP sessions, disabled on all other eBGP sessions (never sent there, and treated as an unrecognized non-transitive attribute when received there).

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
