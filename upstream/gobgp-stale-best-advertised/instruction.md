A peer is sometimes left with a route that is no longer our best path.

Two upstream peers announce the same prefix at almost the same time. Our global RIB ends up with the right best path, but a downstream peer (no ADD-PATH negotiated) sometimes holds the other path instead. It stays wrong until the prefix changes again. It's intermittent and only happens when the best path changes while the earlier announcement is still queued for the downstream peer.

Expected: a peer without ADD-PATH always ends up with the current best path.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
