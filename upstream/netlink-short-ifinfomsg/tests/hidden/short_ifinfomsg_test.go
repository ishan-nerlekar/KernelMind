//go:build linux

package netlink

import "testing"

// A truncated link message must come back from the caller as an error, not a panic: returning nil from
// nl.DeserializeIfInfomsg alone only moves the panic here.
func TestLinkDeserializeShortMessage(t *testing.T) {
	for _, m := range [][]byte{nil, {0, 0, 0, 0}, make([]byte, 15)} {
		link, err := LinkDeserialize(nil, m)
		if err == nil {
			t.Errorf("%d-byte message: got link %v and no error", len(m), link)
		}
	}
}
