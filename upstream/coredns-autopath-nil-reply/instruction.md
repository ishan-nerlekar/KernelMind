autopath: CoreDNS panics when a later plugin drops the query.

autopath is followed by a plugin that can return success without writing any reply, for example acl with a `drop` action. A query that autopath expands over the search path then crashes CoreDNS with a nil pointer dereference in autopath.

Expected: a search path element that produced no reply is skipped, and when no reply was written at all, autopath writes nothing either. No panic.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
