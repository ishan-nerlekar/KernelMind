An ext-community-set for a 4-byte AS route target matches unrelated route targets.

We have an ext-community-set with RT:1.0:100 (the route target of AS 65536 in asdot). Routes tagged RT:100:100, RT:110:100 and others also match it. A set-ext-community remove action for RT:1.0:100 also removes RT:100:100 from routes. Dotted IPv4-address route targets like RT:10.0.0.1:300 have the same problem.

Expected: a literal community value matches only itself. Real regular-expression patterns keep working as before.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
