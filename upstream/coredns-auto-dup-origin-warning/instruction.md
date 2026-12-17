auto: the duplicate-origin warning names the wrong file.

Two files in the auto plugin's directory match the same origin, for example `db.example.org` and an old backup `db.example.org.bak` that the regex also matches. CoreDNS logs

    Multiple zone files match origin "example.org.": using "<backup>" instead of "<live zone file>"

but it actually serves the live zone file and skips the backup. The message is backwards.

Expected: the warning names the file that is being used in the "using" slot and the skipped one after "instead of", both as clean paths.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
