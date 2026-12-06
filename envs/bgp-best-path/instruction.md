# NOC-4519: provB invoice tripled

Finance flagged this month's provB invoice: about three times the usual. provB's account team says most of
our traffic, **in both directions**, has been going through them since late November.

Our contracts:

- **provA (AS65100)** is flat-rate: it should carry all our traffic, outbound and inbound.
- **provB (AS65200)** bills per GB: it's the backup, and should carry traffic only when provA is down. If provA
  goes down, traffic in both directions must move to provB without anyone touching the config.

The Nov 28 security-review change (the bogon filter: private space and anything longer than /24 from providers)
must stay in force.

## The lab

Our edge router `edge1` runs GoBGP. Its config is `/app/net/edge1.toml`; that file is the only thing that's
ours to change. `provA` and `provB` stand in for the providers' routers, and `inet` for the rest of the
internet, which reaches us through both providers.

```
netlab up | down | restart        # start / stop the four routers (restart after editing edge1.toml)
netlab status                     # BGP sessions as each router sees them
netlab rib <router> [prefix]      # a router's routing table: edge1, provA, provB, inet
netlab log <router>               # recent gobgpd log
gobgp -p <port> ...               # the full GoBGP CLI; ports: edge1 50051, provA 50052, provB 50053, inet 50054
```

Fix edge1's configuration so traffic follows the contracts above, for today's destinations and new ones.
There is no internet access.
