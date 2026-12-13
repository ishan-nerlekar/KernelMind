Routes from a 2-byte-AS peer get a malformed AS_PATH.

We receive routes from an old (2-octet AS) speaker carrying AS4_PATH. When the AS_PATH starts with an AS_SET and has the same hop count as the AS4_PATH (or the AS4_PATH starts with an AS_SET), the stored AS_PATH ends up with an empty segment. It counts as a hop in best-path selection and is re-advertised as a malformed AS_PATH: another GoBGP treats the UPDATE as a withdraw, and other speakers reset the session. With confederation segments in the AS_PATH, the merged path also keeps one AS too many.

Expected: merging AS_PATH and AS4_PATH (RFC 6793) never produces an empty segment, and confederation segments are handled correctly.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
