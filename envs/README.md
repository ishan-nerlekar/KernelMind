# Environments (v3)

Hard, verified ops environments: the agent gets a broken network or service and a ticket, and is graded on
how the system behaves afterwards, not on the text it writes. Same layout as `tasks/` (see `kernelmind/task.py`).

| Environment | Tier | What's broken | What the grader checks |
|---|---|---|---|
| `bgp-route-leak` | 3 | Two reports, three faults: the transit neighbor-set still holds provB's pre-renewal address; some provA routes arrive carrying our own customer tag (65001:100), which is never stripped, so they pass the customer export statement; the customer prefix-set misses C's /24s and its customer's block from the IRR as-set. The policy and registrations are only in `/app/docs`. | 11 checks on the other routers' RIBs, including routes announced only after the agent finishes, so a static deny list, rejecting tagged routes or any-length prefix ranges fail. |
| `bgp-max-prefix` | 3 | A transit peer leaks 120 routes and trips a max-prefix limit sized for its old 40; the peer's registered set is also missing both of its customer's blocks, one of them only in the IRR. The policy and registrations are only in `/app/docs`. | 9 checks: session back, customer blocks reachable (including the one only the IRR names), leak not installed, the leak growing by 20 doesn't drop the session, a simulated full-table leak still trips both providers' limits. |
| `bgp-best-path` | 3 | Traffic in both directions crosses the per-GB backup provider: a bogon-filter policy ends with accept-route, so the local-preference policy after it never runs; the AS-path prepend for inbound lands on the primary. Contracts and the still-required bogon filter are only in `/app/docs`. | 8 checks on best paths at edge1 (outbound) and at a stand-in for the internet (inbound), for new destinations too; bogon filter still on; with the primary down, both directions fail over. |
| `bgp-session-flap` | 2 | The primary provider's peer-group sets hold time 9 s and keepalive 15 s, so the session drops every ~15 s. The SLA is only in `/app/docs`. | 5 checks: no flap for 30 s, routing still follows the contracts, and with the provider's router frozen edge1 notices within the 10 s SLA and fails over. |
| `bgp-customer-turnup` | 3 | A new customer's config copied from another's: the peer AS is mistyped, and behind that, its import statement uses the other customer's prefix set. The order form, IRR and policy are only in `/app/docs`; the IRR also registers a second site the ticket never mentions. | 9 checks: the new customer's routes upstream, next week's /24 and its second site too; the existing customer unaffected; neither customer can announce the other's space. |

Every environment ships a reference fix, alternative valid fixes, and at least three plausible wrong fixes
(`controls/`, each naming the checks it must fail). Validate before changing anything:

```bash
kernelmind validate --tasks-dir envs                    # Docker (the real backend)
kernelmind validate --tasks-dir envs --backend local    # quick loop; needs gobgp/gobgpd on PATH
```

To run them in another harness, export to Harbor (Terminal-Bench 2.0) format; only `task.toml` changes, and
controls stay behind:

```bash
kernelmind export --tasks-dir envs --out dist/harbor
harbor run -p dist/harbor/bgp-route-leak -a oracle      # in Harbor
```
