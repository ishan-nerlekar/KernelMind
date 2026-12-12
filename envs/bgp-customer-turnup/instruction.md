# NOC-4541: customer D turn-up not working

Customer D was turned up on edge1 yesterday (Dec 5) and isn't working: they can't reach the internet through
us, and the internet can't reach them.

D's order form, the customers' IRR registrations and our routing policy are in `/app/docs`. Customer C
(AS65300) is live on the same router and must not be affected.

## The lab

Our edge router `edge1` runs GoBGP. Its config is `/app/net/edge1.toml`; that file is the only thing that's
ours to change. `provA`, `provB`, `cust` (customer C) and `custD` (customer D) stand in for the other networks'
routers.

```
netlab up | down | restart        # start / stop the routers (restart after editing edge1.toml)
netlab status                     # BGP sessions as each router sees them
netlab rib <router> [prefix]      # a router's routing table: edge1, provA, provB, cust, custD
netlab log <router>               # recent gobgpd log
gobgp -p <port> ...               # the full GoBGP CLI; ports: edge1 50051, provA 50052, provB 50053, cust 50054, custD 50055
```

Fix edge1's configuration so customer D works and edge1 follows our routing policy, including for routes D
announces later. There is no internet access.
