# Contracts (AS65001)

| Network | AS | Contract |
|---|---|---|
| provA | AS65100 | Primary transit, flat rate. Carries all our traffic and our customers', outbound and inbound. |
| provB | AS65200 | Backup transit, billed per GB. Carries traffic only while provA can't. |
| cust | AS65301, from this change on AS65302 | Customer. Buys transit for 203.0.113.0/24 and 198.18.4.0/24. |

If a provider fails, the other one carries everything: our own prefix, 198.51.100.0/24, and all customer prefixes. Both know
all of them at any time.

From a customer we accept only its own blocks, and only when its own AS originates them.
