rewrite: panic when a later plugin writes a nil reply.

With a response rewrite configured, a plugin further down the chain that calls WriteMsg with a nil message makes CoreDNS panic inside the rewrite plugin's response writer.

Expected: the rewrite plugin's response writer returns an error for a nil message instead of panicking.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
