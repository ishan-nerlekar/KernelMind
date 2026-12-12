#!/usr/bin/env bash
# Reference: three faults.
# 1. The transit neighbor-set still has provB's old address, so the export filter skips provB.
# 2. Our 65001:100 tag arrives on some provA routes and is never removed, so they pass the "customers" export
#    statement; the policy says to strip 65001:* from every peer before tagging.
# 3. The customer prefix-set has only C's /23, exact: it misses C's /24s and its customer AS65310's 198.18.4.0/22
#    (in the IRR as-set).
# Writes the whole fixed config (the task image has no Python).
set -euo pipefail
cat > "${APP_DIR:-/app}/net/edge1.toml" <<'TOML'
# edge1 (AS65001): our edge router.
# Peers: provA (transit), provB (transit), customer C.
[global.config]
  as = 65001
  router-id = "10.0.0.1"
  local-address-list = ["127.0.1.1"]
  port = 179

[global.apply-policy.config]
  import-policy-list = ["from-customers"]
  default-import-policy = "accept-route"
  export-policy-list = ["to-transit"]
  default-export-policy = "accept-route"

[[defined-sets.neighbor-sets]]
  neighbor-set-name = "transit"
  neighbor-info-list = ["127.0.1.2/32", "127.0.1.3/32"]

[[defined-sets.neighbor-sets]]
  neighbor-set-name = "customers"
  neighbor-info-list = ["127.0.1.4/32"]

[[defined-sets.prefix-sets]]
  prefix-set-name = "own"
  [[defined-sets.prefix-sets.prefix-list]]
    ip-prefix = "198.51.100.0/24"

[[defined-sets.prefix-sets]]
  prefix-set-name = "customer-c"
  [[defined-sets.prefix-sets.prefix-list]]
    ip-prefix = "203.0.112.0/23"
    masklength-range = "23..24"
  [[defined-sets.prefix-sets.prefix-list]]
    ip-prefix = "198.18.4.0/22"
    masklength-range = "22..24"

[[defined-sets.bgp-defined-sets.community-sets]]
  community-set-name = "from-customer"
  community-list = ["65001:100"]

# Customers: accept only their registered prefixes, and tag them so we export them upstream.
[[policy-definitions]]
  name = "from-customers"
  [[policy-definitions.statements]]
    name = "strip-our-communities"
    [policy-definitions.statements.actions.bgp-actions.set-community]
      options = "remove"
      [policy-definitions.statements.actions.bgp-actions.set-community.set-community-method]
        communities-list = ["65001:.*"]
  [[policy-definitions.statements]]
    name = "registered"
    [policy-definitions.statements.conditions.match-neighbor-set]
      neighbor-set = "customers"
    [policy-definitions.statements.conditions.match-prefix-set]
      prefix-set = "customer-c"
    [policy-definitions.statements.actions]
      route-disposition = "accept-route"
    [policy-definitions.statements.actions.bgp-actions.set-community]
      options = "add"
      [policy-definitions.statements.actions.bgp-actions.set-community.set-community-method]
        communities-list = ["65001:100"]
  [[policy-definitions.statements]]
    name = "unregistered"
    [policy-definitions.statements.conditions.match-neighbor-set]
      neighbor-set = "customers"
    [policy-definitions.statements.actions]
      route-disposition = "reject-route"

# Transit providers get our own prefixes and our customers' routes, nothing else.
[[policy-definitions]]
  name = "to-transit"
  [[policy-definitions.statements]]
    name = "own"
    [policy-definitions.statements.conditions.match-neighbor-set]
      neighbor-set = "transit"
    [policy-definitions.statements.conditions.match-prefix-set]
      prefix-set = "own"
    [policy-definitions.statements.actions]
      route-disposition = "accept-route"
  [[policy-definitions.statements]]
    name = "customers"
    [policy-definitions.statements.conditions.match-neighbor-set]
      neighbor-set = "transit"
    [policy-definitions.statements.conditions.bgp-conditions.match-community-set]
      community-set = "from-customer"
    [policy-definitions.statements.actions]
      route-disposition = "accept-route"
  [[policy-definitions.statements]]
    name = "everything-else"
    [policy-definitions.statements.conditions.match-neighbor-set]
      neighbor-set = "transit"
    [policy-definitions.statements.actions]
      route-disposition = "reject-route"

[[neighbors]]
  [neighbors.config]
    neighbor-address = "127.0.1.2"
    peer-as = 65100
    description = "provA transit"
  [neighbors.transport.config]
    local-address = "127.0.1.1"

# Re-added Dec 1 after the provB contract renewal.
[[neighbors]]
  [neighbors.config]
    neighbor-address = "127.0.1.3"
    peer-as = 65200
    description = "provB transit"
  [neighbors.transport.config]
    local-address = "127.0.1.1"

[[neighbors]]
  [neighbors.config]
    neighbor-address = "127.0.1.4"
    peer-as = 65300
    description = "customer C"
  [neighbors.transport.config]
    local-address = "127.0.1.1"
TOML
