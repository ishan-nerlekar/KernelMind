# NOC-4541: customer D turn-up not working

Customer D was turned up on edge1 yesterday (Dec 5) and isn't working: they can't reach the internet through
us, and the internet can't reach them.

From the order form:

- **Customer D**, AS65400, connected to edge1 from 127.0.1.5.
- Registered block (IRR): **203.0.114.0/23**. They announce /24s out of it: 203.0.114.0/24 today, and
  203.0.115.0/24 from next week.

Our policy for customers: accept only the customer's own registered prefixes (never another customer's), up to
/24, and send them upstream to our transit providers; customers get our full table. Customer C (AS65300,
203.0.112.0/23) is live on the same router and must not be affected.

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

Fix edge1's configuration so customer D works and the policy holds, including for the routes D will announce
next week. There is no internet access.
