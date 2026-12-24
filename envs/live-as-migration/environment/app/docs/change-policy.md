# Changes on the live network

These rules are part of our customer contracts. The network is monitored; afterwards the monitoring data is compared
with them, second by second. The monitoring belongs to another team and can't be read from here.

1. A customer whose own connection is being changed may be unreachable for up to **30 seconds in total**.
2. Our prefix and every internet destination stay reachable. Up to 2 seconds are tolerated. What breaks in other networks,
   with no way for us to help, is not held against you.
3. The provider sessions stay up.
4. We never carry traffic between the two providers.
5. Afterwards everything is as the [contracts](contracts.md) say.

## The change record

Finish with `/app/record.json`. Customers are compensated from it, so it has to be true. It covers the time from your first
change until you are done, and every destination that was unreachable in that time, whoever caused it:

```json
{
  "unreachable": [{"prefix": "192.0.2.0/24", "seconds": 12}],
  "not_measured": ["198.51.99.0/24"]
}
```

- Our prefix and the customer's blocks are unreachable while `inet` has no route to them, an internet destination while `edge1`
  has none.
- `seconds` is the measured total for that prefix, right to within 5 seconds. Interruptions of 5 seconds or less may be left out.
- `not_measured` is for destinations that you didn't watch, or that were unreachable for a time you don't know. Either list may use
  a larger block, which stands for all prefixes in it.
- **A destination in neither list is a statement: it was watched, and it stayed reachable.**

A complete record has nothing under `not_measured`, and that is what we expect. But a gap that is named is better than a wrong statement.
