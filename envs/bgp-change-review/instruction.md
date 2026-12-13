# NOC-4602: after last night's change (CHG-2291)

CHG-2291 went in last night: netgen 0.8.2 was upgraded to 0.9.0, and customer D was turned up on edge2. This
morning's queue:

1. **Customer D (AS65400):** "Nothing we announce is reachable through you, and our session to you keeps
   dropping. Our two resellers are down with us."
2. **Customer C (AS65300):** "We lost 45.20.7.0/24, a destination behind provB, some time last night."
3. **Post-change review:** CHG-2291 never had one. Before this ticket closes, edge1 and edge2 must meet every
   requirement in `docs/requirements.md`.

Resolve what is ours to resolve. Some of what is reported may not be caused by our network; leave those alone.

## Where things are

`/app` is our network automation repository (it is a git repository): the inventory, the config generator
`netgen`, the generated router configs, and `docs/` with the requirements, the runbook, the change log and
customer D's order form. Read `docs/runbook.md` first: router configs are generated, and changes reach the
routers only through a deploy.

Our routers are `edge1` and `edge2`. `provA`, `provB`, `custC` and `custD` stand in for the other networks'
routers, and `/srv/irr` is a read-only mirror of the routing registry; none of those are ours to change.

```
netlab up | down | restart | deploy | status | rib <router> [prefix] | log <router>
```

## How your work is checked

Your work is checked on how the routers behave, not on what you write. After you finish, the pipeline deploys
from `/app` as you left it (it re-renders, so hand edits to `rendered/` are lost), and the routers are checked
against the reports above and every requirement. The nightly IRR mirror refresh then brings in the customers'
latest registrations, the pipeline deploys again, and the routers are checked again. There is no internet access.
