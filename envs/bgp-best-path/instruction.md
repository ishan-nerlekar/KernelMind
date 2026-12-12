# NOC-4519: provB invoice tripled

Finance flagged this month's provB invoice: about three times the usual. provB's account team says most of
our traffic, **in both directions**, has been going through them since late November.

Our transit contracts and the edge1 change log are in `/app/docs`.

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

Fix edge1's configuration so traffic follows our contracts, for today's destinations and new ones, without
undoing earlier changes that are still required.
There is no internet access.
