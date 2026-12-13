UPDATEs from a 2-byte-AS peer with AS4_AGGREGATOR are mishandled.

Two cases with a peer that does not support 4-octet AS numbers:
1. The UPDATE has AGGREGATOR with AS 65010 (not AS_TRANS 23456) and also AS4_AGGREGATOR and AS4_PATH. GoBGP replaces the aggregator AS with the AS4_AGGREGATOR value and merges AS4_PATH into AS_PATH.
2. The UPDATE has AS4_AGGREGATOR but no AGGREGATOR. GoBGP resets the session with a NOTIFICATION.

Expected (RFC 6793 4.2.3): if the AGGREGATOR AS is not AS_TRANS, AS4_AGGREGATOR and AS4_PATH are ignored. An AS4_AGGREGATOR without AGGREGATOR must not reset the session.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
