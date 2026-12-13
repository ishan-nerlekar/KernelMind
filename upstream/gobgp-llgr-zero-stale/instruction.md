Sessions with FRR peers go down twice after a restart.

We run long-lived-enabled. FRR in its default helper-only mode sends a Graceful Restart capability with no families and an LLGR capability listing each family with a long-lived stale time of 0. After the session comes back up, any later TCP connection from that peer (for example a delayed connect) closes the freshly established session as a graceful restart, so the session goes down a second time.

Expected (RFC 9494 4.2, RFC 4724 5): a peer whose GR and LLGR times are both zero for every family has no restart procedures; a second connection while Established must be tracked until it sends OPEN instead of ending the session.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
