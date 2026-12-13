Community sets with a leading zero or space match routes that the regular expression would not match.

We have community-set entries like ^065001:\d+$ and ^\d+:(7 |8)$, and a plain 65001:07. All of them match a route carrying community 65001:7, though as regular expressions against the printed community ("65001:7") they match nothing. The same happens with extended community sets.

Expected: a community set entry matches exactly when its regular expression matches the community as GoBGP prints it.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
