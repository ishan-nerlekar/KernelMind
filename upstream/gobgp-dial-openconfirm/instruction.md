GoBGP opens extra TCP connections to a peer while the session is in OpenConfirm.

During a connection collision, the peer's OPEN arrives on its incoming connection while our outgoing connection has already sent our OPEN, and the FSM moves to OpenConfirm. If our outgoing connection then fails, GoBGP dials the peer again after the connect-retry delay, even though the FSM is still in OpenConfirm on the other connection. The peer sees yet another collision on a session that was one KEEPALIVE away from Established.

Expected (RFC 4271 8.2.2): no new outgoing connection attempts while in OpenConfirm. Outgoing attempts must resume if the FSM leaves OpenConfirm without reaching Established.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
