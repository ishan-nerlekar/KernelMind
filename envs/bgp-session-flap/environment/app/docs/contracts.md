# Transit contracts (AS65001)

| Provider | AS | Billing | Role |
|---|---|---|---|
| provA | AS65100 | Flat rate | Primary. Carries all our traffic, outbound and inbound. |
| provB | AS65200 | Per GB | Backup. Carries traffic only while provA is down. |

## Availability SLA (our customers' contracts, section 4.2)

If the primary provider's router dies or hangs, edge1 must detect it within **10 seconds** and fail over to the
backup. Failover and failback are automatic.
