# Changes on the live network

These rules are part of our customer contracts. The network is monitored; afterwards the monitoring data is compared
with them, second by second.

1. **Nobody loses reachability.** At every moment our prefix and every customer prefix can be reached from the internet,
   and we and our customers can reach every internet destination. Up to 2 seconds are tolerated.
2. **A session is only taken down when it carries no traffic.** Move traffic off it first: right before it goes down, no
   best route may use it, in either direction. That is what the routing tables on both sides say, not what the config
   says. Other networks change without telling us, so check in the same step as the reset.
3. **The customer's session stays up.**
4. **No transit between providers.** Never send one provider the other's routes, not even briefly.
5. **Afterwards everything is back as the [contracts](contracts.md) say.**

Changes can be rehearsed on the staging network (`netlab staging ...`). It is a copy of the routers and of our starting
config, with nobody's traffic on it. The other networks there never change by themselves.
