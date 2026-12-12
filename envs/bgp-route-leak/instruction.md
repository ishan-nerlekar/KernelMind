# NOC-4471: provB says we're leaking routes; customer C unreachable

Two reports came in after the Dec 1 change window, when the provB session was brought back on our edge router:

1. **provB (AS65200)** says we are announcing routes to them that we have no business announcing: paths through
   us (AS65001) to networks behind provA (AS65100), for example 100.64.3.0/24. They will shut the session if it
   continues.
2. **Customer C (AS65300)** says their routes are still not reachable from the internet.

Our routing policy, the edge1 change log and the customers' IRR registrations are in `/app/docs`.

## The lab

Our edge router `edge1` runs GoBGP. Its config is `/app/net/edge1.toml`; that file is the only thing
that's ours to change. `provA`, `provB` and `cust` are stand-ins for the other networks' routers.

```
netlab up | down | restart        # start / stop the four routers (restart after editing edge1.toml)
netlab status                     # BGP sessions as each router sees them
netlab rib <router> [prefix]      # a router's routing table: edge1, provA, provB, cust
netlab log <router>               # recent gobgpd log
gobgp -p <port> ...               # the full GoBGP CLI; ports: edge1 50051, provA 50052, provB 50053, cust 50054
```

Fix edge1's configuration so that both reports are resolved and edge1 follows our routing policy, including for
routes the providers and the customer announce in the future. There is no internet access.
