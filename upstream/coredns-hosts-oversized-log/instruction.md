hosts: entries with an over-long field disappear without any log message.

A hosts file has a line whose address or a host name is longer than the parser's field limit. The over-long name is dropped, and when the address is the over-long field the whole line is dropped, but nothing is logged: the hosts file simply looks shorter than it is. A field that crosses the parser's read buffer is affected the same way.

Expected: every dropped field is reported once, as an error, naming the source and line, for example

    [ERROR] plugin/hosts: Hosts file "/etc/hosts", line 2: address longer than 1024 bytes, dropping the line

(for a dropped name, "... name longer than 1024 bytes, dropping the name"). Entries inlined in the Corefile are reported as "Inline hosts entries" instead of a file. The other entries keep loading, and line numbers stay right after a dropped field.

The CoreDNS source is in /app (Go, module github.com/coredns/coredns). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
