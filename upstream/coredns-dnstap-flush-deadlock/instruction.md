dnstap: CoreDNS stops logging, and later hangs, after a dnstap sink disconnects.

With dnstap sending to a socket sink, when a connected sink goes away (a flush to it fails), dnstap logging stops for every sink and never recovers, and shutting CoreDNS down hangs.

Expected: a sink whose flush fails is removed, and dnstap keeps sending to the other sinks; nothing deadlocks.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
