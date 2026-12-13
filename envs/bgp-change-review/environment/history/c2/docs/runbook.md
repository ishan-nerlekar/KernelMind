# Runbook

## How a change reaches the routers

1. Edit `inventory/` (or `netgen/` for a generator change).
2. `netlab deploy` renders both routers with netgen and restarts the lab. The pipeline runs the same deploy
   every hour, and again after the nightly IRR mirror refresh. Nothing else ever touches the routers.

`rendered/` is output. A hand edit there lasts until the next deploy.

## netgen

```
python3 -m netgen render           # write rendered/edge1.toml and rendered/edge2.toml
python3 -m netgen cone custD       # what the IRR mirror lets a customer announce
```

netgen reads the IRR mirror from `/srv/irr` (set `NETGEN_IRR=<dir>` to render against a copy, for example to
try out a registry change before it arrives). The mirror is refreshed every night from the registry; customers
change their registrations without telling us.

To keep renders fast, netgen keeps each session's rendered fragment in `state/cache.json` and rebuilds a
fragment only when its inputs change. The cache is kept between deploys.

## The lab

Six routers run as local processes: `edge1` and `edge2` are ours; `provA`, `provB` (transit), `custC` and
`custD` (customers) stand in for the other networks.

```
netlab up | down | restart     # start / stop the routers with the configs in rendered/
netlab deploy                  # netgen render, then restart
netlab status                  # BGP sessions as each router sees them
netlab rib <router> [prefix]   # a router's routing table
netlab log <router>            # recent gobgpd log
gobgp -p <port> ...            # the full GoBGP CLI: edge1 50051, edge2 50052, provA 50061, provB 50062,
                               # custC 50071, custD 50072
```

You may use the stand-in routers to test (for example announce a test route from one, or stop one), as long
as the lab is restarted afterwards. Their configs and what they announce are not ours to change.

GoBGP peers back off for a minute or more after a session drops, and a session torn down by a max-prefix
limit stays down. Restart the lab instead of waiting.
