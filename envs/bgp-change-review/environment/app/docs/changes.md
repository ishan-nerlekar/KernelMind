# Change log

| When (UTC) | Ticket | Change |
|---|---|---|
| 2025-03-02 | NOC-4011 | provA turned up on edge1. |
| 2025-06-11 | NOC-4088 | provB turned up on edge2. |
| 2025-10-14 | NOC-4102 | Customer C (AS65300) turned up on edge1. |
| 2026-06-20 | NOC-4120 | edge3 (pnq1) decommissioned; its provC and customer E sessions disabled in the inventory. |
| 2026-12-08 21:30 | CHG-2291 | netgen 0.8.2 -> 0.9.0 deployed (release notes below). Inventory timers converted to milliseconds. All sessions re-rendered. |
| 2026-12-08 22:10 | CHG-2291 | Customer D (AS65400) added on edge2 and deployed. Order form: `orders/NOC-4590-customer-d.md`. |
| 2026-12-08 22:40 | (nightly) | IRR mirror refreshed from the registry. |
| 2026-12-08 23:00 onwards | (hourly) | Deploys report "up to date". |

## netgen 0.9.0 release notes

- Customer filters check each route's origin AS against its route object, and follow nested as-sets.
- Customer routes longer than /24 are no longer accepted (security review SEC-212).
- Our own communities (`65001:*`) are removed from routes learned over eBGP (SEC-212).
- Customer max-prefix limits are computed from the IRR instead of being hand-entered in the inventory.
- Timers in the inventory are in milliseconds (`keepalive_ms`, `hold_ms`).
- Fragment cache: a session is re-rendered only when its inputs change. A full render went from about 40 s
  to under a second.
