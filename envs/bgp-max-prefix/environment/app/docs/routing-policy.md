# AS65001 routing policy (rev. 7, Sep 2026)

Applies to every eBGP session on our edge routers.

## What we accept

From every peer, provider or customer: a route only if an IRR route object covers it, that object's origin AS is
in the peer's registered as-set, and the route is no longer than /24. Everything else is dropped. Registrations
are in `irr/`, exported nightly from our IRR mirror.

## Max-prefix limits

Every transit session has a max-prefix limit, as protection against a full-table leak: about 25% headroom over
what the peer currently sends, and never more than 500. Review the limit when a peer's registrations change.

## What we send

- **Transit providers (provA AS65100, provB AS65200):** our own prefix (198.51.100.0/24) and our customers'
  routes. Nothing else.
- **Customers:** everything we have.
