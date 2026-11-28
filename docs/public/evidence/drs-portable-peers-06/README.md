# Green discovers a pizzeria over mutually authenticated TLS

On 28 November 2026, a Green customer, discovery service (DRS) and pizzeria ran from three installation directories on one Mac. Each participant owned its runtime, state and private keys. Operators exchanged public peer records and verified their fingerprints. The customer asked DRS where the menu was available, then fetched the signed offer directly from the pizzeria over loopback TCP.

## Two menu revisions

| Recorded by the Green HTTP handler | Quantity | Unit price | Draft total |
| --- | ---: | ---: | ---: |
| First menu revision | 2 | 12 GAME_EUR | 24 GAME_EUR |
| After the owner published the second revision | 2 | 15 GAME_EUR | 30 GAME_EUR |

The handler recorded one draft after the first fetch and both drafts after the second. The test used the normal Green entry, served its HTML and exercised its HTTP handler. The final run recorded eight TLS 1.3 connections with mutual certificate authentication and sixteen endpoint observations. The observed cipher suite was `TLS_AES_256_GCM_SHA384`. Four native Work results were recorded, two at the pizzeria and two at the customer. Orders, payments, bank and kitchen effects, and external model calls were zero.

## What the checks established

- **Peer identity.** On a permitted network destination, a peer presenting an unapproved certificate produced zero accepted offers, drafts or native Work. The boundary suite ran on an earlier candidate; the reviewed transport, identity and access-check code used for these controls matched the final build.
- **Cockpit access.** The normal Green handler returned HTTP 403 for each of three requests with an incorrect token, origin or host. Each left the draft count unchanged.
- **Readback.** A passive reader reopened the saved drafts. Separate checks rejected a missing witness and two correctly serialized, modified copies. One changed the recorded TLS identity and the other changed the offer fetch body. Passive reading created zero new Work or effects and restored no active authority.
- **Shutdown.** Each owner could stop its own process. After the customer stopped, discovery stopped while the pizzeria was still running. The pizzeria then stopped. All three processes exited normally.

## Scope of this rehearsal

All three installations ran under one operating-system user. The observed traffic stayed on the same physical Mac. Trust came from owner-pinned test identities. A two-Mac route and long-lived peer identity across a fresh session still require separate work or verification.

A dedicated Chrome attempt ended when the browser and screen-capture tools became unavailable. It recorded one publisher Work result, zero customer fetches and zero drafts. That failed attempt remains in the record. An earlier controlled run separately recorded eight TLS connections and four Work results. The final HTTP integration supplies the two-draft result above. Visual Chrome interaction on this build remains unverified.

The XML separates the three runs and records the final source build, negotiation, readback controls and test boundaries. The previous experiment shows how the three participants exchanged menu data over local TCP. [Machine-readable record](portable-peers.xml) | [Earlier loopback experiment](../drs-network-discovery-05/)
