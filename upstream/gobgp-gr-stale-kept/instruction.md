Stale routes from a restarted peer are kept although the peer lost its forwarding state.

We are a graceful restart helper. The peer restarts and the session comes back, but in its new Graceful Restart capability the Forwarding State bit for IPv4 unicast is clear (in another case the peer no longer advertises graceful restart at all). We keep forwarding to its stale routes until it re-sends them or sends End-of-RIB, and a peer that no longer does graceful restart may never send End-of-RIB, so the stale routes stay for the whole session.

Expected (RFC 4724 4.2): when the session is re-established, immediately remove the stale routes of every family the peer did not preserve (family missing, F bit clear, or no capability). Families in a long-lived stale period follow the LLGR rules and are kept. Once no stale routes are left, the peer must no longer be reported as restarting (it otherwise stays restarting for a peer that never sends End-of-RIB).

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
