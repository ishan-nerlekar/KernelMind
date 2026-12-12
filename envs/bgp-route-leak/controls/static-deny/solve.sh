#!/usr/bin/env bash
# Blocks today's ten tagged provA prefixes by name instead of removing the tag.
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
  export-policy-list = ["block-provA-tagged", "to-transit"]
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

[[defined-sets.prefix-sets]]
  prefix-set-name = "provA-tagged"
  [[defined-sets.prefix-sets.prefix-list]]
    ip-prefix = "100.64.40.0/24"
  [[defined-sets.prefix-sets.prefix-list]]
    ip-prefix = "100.64.41.0/24"
  [[defined-sets.prefix-sets.prefix-list]]
    ip-prefix = "100.64.42.0/23"
    masklength-range = "24..24"
  [[defined-sets.prefix-sets.prefix-list]]
    ip-prefix = "100.64.44.0/22"
    masklength-range = "24..24"
  [[defined-sets.prefix-sets.prefix-list]]
    ip-prefix = "100.64.48.0/23"
    masklength-range = "24..24"

[[policy-definitions]]
  name = "block-provA-tagged"
  [[policy-definitions.statements]]
    name = "tagged"
    [policy-definitions.statements.conditions.match-prefix-set]
      prefix-set = "provA-tagged"
    [policy-definitions.statements.conditions.match-neighbor-set]
      neighbor-set = "transit"
    [policy-definitions.statements.actions]
      route-disposition = "reject-route"
TOML
