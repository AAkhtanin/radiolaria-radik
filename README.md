# Radik — source preservation checkpoint

This project currently publishes a **source-only snapshot**, not a complete mirror
of the original Git repository. Missing historical objects were not reconstructed.

- [Stage08 WIP source](https://gitlab.com/radiolaria/radik/-/tree/wip/stage08-resume0195-20261109)
- [WIP status and limits](https://gitlab.com/radiolaria/radik/-/blob/wip/stage08-resume0195-20261109/PUBLICATION_STATUS_STAGE08.md)
- [Exact source manifest](https://gitlab.com/radiolaria/radik/-/blob/wip/stage08-resume0195-20261109/SOURCE_CHECKPOINT_MANIFEST.json)
- [Recorded origin and missing history](PUBLICATION_ORIGIN_STAGE08.json)

The source branch preserves the unfinished RESUME0195 checkpoint. Stage08 is
**WIP, not accepted, not complete, not a release, and paused**. Runtime stores,
credentials, journals and local authority are not restored by cloning it.

Historical accepted Stage07 publication was `d67375e9a7801419251e10088285766a2f52f703`
(finite PURE U3 scope). Four primary documents are retained with exact bytes in
the WIP source tree. This does not establish acceptance of Stage08.

The original source HEAD is `84a58338b588aee7e3286a2539f8c71b436ee204`.
The new branches have independent roots. Old local history, source, index and
production state remain untouched. No historical tag has been fabricated.

See [LICENSE](LICENSE). Existing source attribution and historical evidence authors
are retained within the preserved files.
