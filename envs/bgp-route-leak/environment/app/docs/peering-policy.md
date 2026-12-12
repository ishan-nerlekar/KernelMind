# AS65001 routing policy (rev. 7, Sep 2026)

Applies to every eBGP session on our edge routers.

## Communities

`65001:*` communities are ours. Only our own routers set them, so any `65001:*` community that arrives from a
peer is removed before our own policy runs. On import we tag customer routes `65001:100`; nothing else uses it.

## Transit providers (provA AS65100, provB AS65200)

- **Send:** our own prefix (198.51.100.0/24) and our customers' routes. Nothing else: we never give one provider
  a path to another.
- **Accept:** everything they send.

## Customers

- **Accept:** a route only if an IRR route object covers it, that object's origin AS is in the customer's
  registered as-set, and the route is no longer than /24. Drop everything else.
- **Send:** everything we have.

Customer registrations are in `irr/`, exported nightly from our IRR mirror.
