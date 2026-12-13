Replacing a defined set doesn't change what existing policies match.

We replace a prefix-set via the API (AddDefinedSet with replace) from 10.0.0.0/8 to 192.168.0.0/16. ListDefinedSet shows the new contents, but the policy statements that use the set keep matching 10.0.0.0/8 and ignore 192.168.0.0/16 for new routes. Deleting and re-adding the policy works around it.

Expected: after a replace, every policy using the set matches the new contents (routes already in the tables are re-evaluated only on soft reset, as with any policy change). This applies to all defined-set types.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
