Zone data served by the file plugin gets corrupted when autopath is in front of it.

We run autopath in front of the file plugin. After a while, answers for some names in the zone come back wrong: owner names replaced by CNAME records pointing at search-path names, and A records missing. Each further autopath query that resolves on a later search path element makes it worse. The damage stays until the zone is reloaded, and an AXFR of the zone exports it too.

Expected: autopath never changes the zone's stored records. The client still gets the CNAME followed by every record of the answer.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
