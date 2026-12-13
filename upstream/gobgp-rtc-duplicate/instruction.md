Duplicate Route Target membership updates make GoBGP resend VPN routes.

With route target constraint (RTC), a peer sometimes sends the same RT membership update again (re-announcing a membership it already has, or withdrawing one it already withdrew). Each time, GoBGP sends that peer another round of VPN route updates or withdrawals for the RT although nothing changed.

Expected (RFC 4684 section 6, minimum set of updates): an RTC update that doesn't change whether the peer is interested in that RT produces no VPN updates. Memberships with a different origin AS are still separate memberships.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
