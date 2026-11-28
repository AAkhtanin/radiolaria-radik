# NETWORK-14R live menu acceptance

The pizzeria received a signed transfer of the proposal from a live Green session. The merchant preview showed pepperoni becoming unavailable and mushroom pizza being added at 14.25 GAME_EUR. The independent customer verified signed menu revision 1. Revision 2 remained unpublished when the merchant's authority to publish expired.

| What happened in this scene | Evidence |
| --- | --- |
| Green completed the merchant task | One task submission. Orchestrator, Architect and Critic each returned one completed response. The controller observed queued, running and completed states. |
| The merchant received the exact proposed change | One signed transfer linked the saved result and its preview in the same scene. The preview kept the pepperoni price at 13.50 GAME_EUR while changing its availability. |
| The merchant had an opportunity to publish | The preview-ready notice recorded 228 seconds remaining on the original 300-second grant. This timestamps readiness of the preview. Whether a person saw the notice or clicked the button is unknown. |
| The source of the menu retained revision 1 | The record contains zero accepted merchant confirmations and zero new menu publications. The independent customer's one signed read returned revision 1. |
| History remained readable | Passive readback succeeded. The Green session exited normally. There were zero model HTTP retries, replayed operations, new orders, debits, kitchen tickets or cooking events. |

Green used all three authorized role attempts. Native Work ran once in Green and once in the menu flow. The preflight used zero external calls. The independent reviewer examined source and saved records. The three live role calls belong to the original run.

**What remains open.** End-to-end live acceptance requires an active merchant grant, a recorded confirmation for the exact preview, a signed revision 2 and an independent customer's verified read of that revision in the same live scene. An earlier connected, controlled run demonstrated this sequence and separately showed that an HTTP 422 left revision 1 in place. Those results belong to that control.

The [XML report](network-live-acceptance.xml) records the observed counts, grant timing, scope and evidence digests. Its archive digest identifies the private source package for reviewers who hold a copy.
