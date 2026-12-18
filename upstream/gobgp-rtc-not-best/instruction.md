A PE that joins a Route Target doesn't get a VPN route that carries it, when that route isn't the best path.

GoBGP is our route reflector for VPNv4, with route target constraint (RTC, RFC 4684). PE7 negotiated ADD-PATH send for VPNv4 with us (up to 4 paths per prefix). Two PEs advertise the same VPNv4 route (same RD and prefix): PE1's carries RT 65000:1 and is our best path; PE2's carries only RT 65000:100.

When PE7 sends an RTC membership for 65000:100, it doesn't get PE2's route, although PE7 imports that RT and accepts several paths per prefix. When PE7 later withdraws its 65000:100 membership, GoBGP doesn't withdraw PE2's route from it either. Memberships for an RT that the best path carries work.

Expected: when a peer's RTC membership for an RT is added or withdrawn, GoBGP sends or withdraws every VPN path that peer may receive and that carries that RT, whether or not it is the best path. A peer without ADD-PATH send still gets only the best path.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Find and fix the cause in the source. Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
