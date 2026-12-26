# How should a caller preserve the origin of a write across Rattle libraries?

We are studying recovery after a lost reply. Two cases are pending. The first receiver validates its document. The second stores its document. Both report success. Only the second case should close.

In a small Rattle example, a caller accidentally swaps the two reports. Each call to `receive` satisfies its preconditions and follows its contract. Exactly one case still closes. The caller closes the wrong one.

We changed only the order of two arguments in a tuple. Rattle rejected the caller's per-case postcondition while the aggregate and conditional copy-count checks stayed sealed. Restoring that one line restored every target product byte for byte. We ran this reduction twice using one local Linux compiler through the Direct pipeline. The [instructions](README_EN.md) show how to reproduce it from a prepared checkout.

Our example assumes that the reports are authentic and supplied in the intended positions at entry. We want to express that assumption across a library boundary. After rollback, a fresh verification may yield exactly the same data within the same session.

**Which Rattle or AnTT pattern would you use to tie a durable-write witness to both the case and the live verification attempt across separately verified libraries?** For instance, could the producer expose a proof indexed by a fresh attempt identity, with the caller proving that this identity is still current at consumption? We are interested in how to express freshness and invalidate old witnesses without exposing the producer's private state.
