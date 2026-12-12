# AS65001 routing policy (rev. 7, Sep 2026)

## Customers

- **Accept:** a route only if an IRR route object covers it, that object's origin AS is in the customer's
  registered as-set, and the route is no longer than /24. Never another customer's space. Drop everything else.
- **Send:** everything we have (full table).
- Customer routes go upstream to both transit providers.

## Transit providers (provA AS65100, provB AS65200)

- **Send:** our own prefix (198.51.100.0/24) and our customers' routes. Nothing else.
- **Accept:** everything they send.

Customer registrations are in `irr/`, exported nightly from our IRR mirror. Order forms are in `orders/`.
