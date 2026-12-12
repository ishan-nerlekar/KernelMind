# NOC-4533: provA session flapping

Since provA's maintenance window last night, our session to **provA (AS65100)**, our primary transit, has been
going up and down every few seconds. Each time it drops, traffic swings to provB (the per-GB backup) and back.
provA says nothing changed on their side that should affect us.

Our transit contracts and the availability SLA are in `/app/docs`; both still apply.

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

Fix edge1's configuration so the provA session is stable and edge1 meets our contracts and SLA. There is no
internet access.
