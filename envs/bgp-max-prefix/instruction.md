# NOC-4502: provB session down since this morning

Our session to **provB (AS65200)** dropped at 06:40 and hasn't come back. Since then:

- **Customer C** reports they can't reach networks behind provB, in particular provB's customer
  AS65201 (45.21.0.0/16).
- provB's NOC confirms they are leaking routes from their other upstream (AS65400) to us. They're fixing it,
  but it will take about a week. We need to be back up with provB before then, without carrying their leak.

Our policy for every peer:

- Accept only the peer's registered routes. Registrations (IRR): provA 45.10.0.0/16; provB 45.20.0.0/16
  and, since last month, its customer AS65201's 45.21.0.0/16; customer C 203.0.112.0/23. Peers may announce
  anything up to /24 inside their registrations.
- Every transit session keeps a max-prefix limit, as protection against a full-table leak: about 25%
  headroom over what the peer currently sends, and never more than 500.
- Transit providers get our own prefix (198.51.100.0/24) and our customers' routes; customers get everything.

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

Fix edge1's configuration so the provB session is back, customer C can reach provB's customers, and the
policy above holds, including when provB's leak grows or its customer announces new routes. There is no
internet access.
