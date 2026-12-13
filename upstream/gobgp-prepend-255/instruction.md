Prepending our AS 255 times produces a wrong AS_PATH.

An export policy prepends our AS 65000 with repeat 255. For routes whose AS_PATH starts with an AS_SEQUENCE (say 65001 65002), the advertised path doesn't contain 255 copies of 65000 followed by the original ASes: some of the original AS numbers appear again in place of our own AS. Smaller repeat counts are fine.

Expected: the prepended path is correct for any repeat up to 255; what doesn't fit into the first segment goes into a new AS_SEQUENCE segment in front (RFC 4271 5.1.2), also when the existing first segment is already long.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
