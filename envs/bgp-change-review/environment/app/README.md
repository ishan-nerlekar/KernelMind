# netops: edge router configuration for AS65001

The edge routers' BGP configs are generated, never written by hand.

```
inventory/    routers and eBGP sessions (the source of truth we own)
netgen/       the generator: inventory + IRR mirror -> rendered/<router>.toml
rendered/     what the routers run; overwritten by every deploy
state/        netgen's fragment cache
docs/         requirements, runbook, change log, order forms
```

Start with `docs/runbook.md`. What the routers must do is in `docs/requirements.md`.
