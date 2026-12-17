hosts: every entry after a very long line is ignored, silently.

Our generated hosts file has one line of about 100 KB (a host with many aliases). Names on that line and on every line after it don't resolve; the entries before it work. Nothing is logged.

Expected: lines up to 1 MiB are read normally, so entries after such a line resolve. If reading the file still stops early, log an error saying so.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
