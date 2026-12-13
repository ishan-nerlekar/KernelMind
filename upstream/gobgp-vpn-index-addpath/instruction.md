Route target constraint stops sending some VPN routes when ADD-PATH and non-ADD-PATH paths mix.

A VPN prefix has paths from an ADD-PATH peer and from a peer without ADD-PATH. Two problems:
- when the ADD-PATH best path is withdrawn and the path without a path ID becomes best, that new best is never redistributed by RTC to interested peers;
- when a path without a path ID becomes best over an ADD-PATH path, the ADD-PATH path is forgotten for RTC purposes although it is still in the table.

Expected: RTC always distributes the current best path of each VPN destination, plus every ADD-PATH path that is still known.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
