# Requirements for the edge routers (rev. 9, Dec 2026)

After any deploy, edge1 and edge2 must meet all of these with the inventory and the IRR mirror as they are
at that moment.

**R1. Generated configs.** The routers run exactly what `netgen render` produces from `inventory/` and the IRR
mirror. A deploy re-renders and restarts them; hand edits to `rendered/` do not survive it. A change to the
inventory or to the IRR mirror takes effect at the next deploy.

**R2. Customer routes.** A route from a customer is accepted only if all of these hold; anything else from a
customer is dropped:

- an IRR route object covers it (same prefix, or a more specific of it);
- that object's origin AS is in the customer's as-set, with nested as-sets followed;
- the route's own origin (the last AS in its path) is that object's origin AS;
- it is no longer than /24.

Accepted customer routes are tagged `65001:100`.

**R3. Our communities.** `65001:*` communities are ours. They are removed from every route learned from another
network (eBGP) before any other policy runs, and kept between our own routers.

**R4. What we send.** Transit providers get our own prefix (198.51.100.0/24) and accepted customer routes,
nothing else: never one provider's routes to another. Customers get everything we have.

**R5. Timers.** Every eBGP session uses keepalive 10 s and hold time 30 s, so a peer that dies or hangs is
noticed within 30 seconds.

**R6. Max-prefix limits.** Counted on what the peer sends, before filtering.

- Customers: four routes for every IRR route object in the customer's as-set (nested sets followed), and
  never fewer than 20.
- Transit providers: the figure on the peering form (`max_prefix` in the inventory).

**R7. Not ours to change.** The IRR mirror is a read-only copy of the registry. The other networks' routers
(provA, provB, custC, custD) are theirs.
