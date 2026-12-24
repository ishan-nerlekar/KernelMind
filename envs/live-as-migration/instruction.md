# CHG-4602: the customer moves to a new AS number

Our customer **cust (AS65301)** has bought another company and moves its network to **AS65302**. Its router, its addresses and
its two blocks stay the same. The customer is ready and waits for our call. Please move our side over now. It is done when the
customer's session runs with AS65302, the network is as the contracts say, and the change record is filed.

**This is the live network and customers are using it.** `/app/docs/change-policy.md` says what has to hold while you
work, and what belongs in the change record, `/app/record.json`. The contracts are in `/app/docs/contracts.md`.

Our edge router `edge1` runs GoBGP. Its config is `/app/net/edge1.toml`; editing the file changes nothing until you load
it. You work on the router through `netlab`:

```
netlab status                       # edge1's BGP sessions
netlab session <neighbor>           # one session in detail
netlab rib <router> [prefix]        # a routing table: edge1, or the looking glass of provA, provB, inet, cust
netlab received|advertised <neighbor>
netlab log | running                # edge1's recent log; the config it last loaded
netlab apply                        # load /app/net/edge1.toml into edge1 (gobgpd reload)
netlab refresh <neighbor> in|out    # process a neighbor's routes again / send it ours again; the session stays up
netlab reset <neighbor>             # drop a session; it comes back by itself, usually within a minute
netlab call cust                    # tell the customer to switch now; they do it within seconds and can't go back
```

Neighbors are `provA`, `provB` and `cust`; `inet` is the rest of the internet, reached through both providers. There is no
internet access.
