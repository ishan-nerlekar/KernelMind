# Transit contracts (AS65001)

| Provider | AS | Billing | Role |
|---|---|---|---|
| provA | AS65100 | Flat rate | Primary. Carries all our traffic, outbound and inbound. |
| provB | AS65200 | Per GB | Backup. Carries traffic only while provA is down. |

Failover must be automatic: if provA goes down, traffic in both directions moves to provB without anyone
touching the config, and moves back when provA returns.
