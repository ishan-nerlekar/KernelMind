netlink: a truncated link message panics the program.

Listing or subscribing to links, our program occasionally panics with an index out of range in the netlink library while decoding a link message: the kernel's reply contained an NLMSG_DONE or NLMSG_ERROR whose payload is only 4 bytes, shorter than an ifinfomsg.

Expected: decoding a buffer shorter than an ifinfomsg never panics. `nl.DeserializeIfInfomsg` returns nil for such a buffer, and the callers skip the message (or return an error saying a short ifinfomsg was received) instead of using it.

The netlink library source is in /app (Go, module github.com/vishvananda/netlink). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
