Changing a neighbor's BFD timers takes its BFD session down.

Any change to a neighbor's BFD configuration in GoBGP deletes the BFD session and adds a new one, so changing desired-minimum-tx-interval, required-minimum-receive or detection-multiplier drops the session and brings up a new one with a new discriminator. RFC 5880 section 6.8.3 says these values "may be modified at any time without affecting the state of the session".

Expected:

- Adding a BFD peer again (bfdServer.addPeer, and UpdatePeer for a BGP neighbor) with only the timers changed keeps the running session (the same *bfdPeer, not stopped), with its source address, bind-to-device and dynamic-neighbor identity, and the session takes the new timers. A change of anything else that needs a new socket (source, interface, TTL, multihop, or port) still replaces the session.
- The session applies new timers on its own goroutine, following RFC 5880 sections 6.8.3 and 6.8.6:
  - A change of bfd.DesiredMinTxInterval or bfd.RequiredMinRxInterval initiates a Poll Sequence, if there is a remote session to poll. A change of only the detection multiplier needs no Poll Sequence.
  - While Up, an increased bfd.DesiredMinTxInterval does not take effect for transmission until the Poll Sequence ends (the Final arrives): the previous transmit interval is used until then. Likewise a reduced bfd.RequiredMinRxInterval keeps the previous value in the Detection Time until the Final. Other changes take effect at once.
  - While not Up, the transmit interval stays under the one-second floor of section 6.8.3, and nothing is held.
  - A new configuration, whatever it changes (a change of only the detection multiplier too), waits for any Poll Sequence in flight to end, and then for a packet with the Final bit clear, before it applies.
  - In packet reception, the Final bit is processed before the state transition (the order of section 6.8.6), so a packet that carries Final while taking the session from Init to Up does not end the Poll Sequence its own Up transition starts.

The hidden tests use these names, which you must add to bfdPeer in pkg/server:

- `nextConfig atomic.Pointer[oc.BfdConfig]`: a configuration handed to the session and not yet applied; nil once the session has applied it.
- `applyNextConfig()`: called on the session's goroutine; applies nextConfig if the rules above allow it now, and clears it once applied.
- `applyConfig(config oc.BfdConfig)`: applies a configuration to the session at once (on the session's goroutine).
- `heldTxInterval, heldRxInterval time.Duration`: the previous bfd.DesiredMinTxInterval and bfd.RequiredMinRxInterval while a change of them is held until the Final, as above; zero when nothing is held.

The GoBGP source is in /app (Go, module github.com/osrg/gobgp/v4). Keep the existing behaviour everywhere else. Your change is graded with the project's own tests plus hidden tests.
