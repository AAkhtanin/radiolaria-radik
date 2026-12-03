# Online Pizzeria 21.3 sources

The tested client comes from commit `455434cdc52ffb17036c6a1012ab96a4460162ef`. Apply the 26 files and modes listed in [DELTA.json](DELTA.json) to the [pinned 21.2 archive](https://gitlab.com/radiolaria/radik/-/raw/74f90e6fed7a63a055a4d0cb18b84014e3f68964/docs/public/downloads/Radik_Online_Pizzeria_21.2_Mac_arm64.tar.gz?inline=false). The donor SHA-256 is `3926c29836c64979ffee5e30cbb2f043d8563f8433f15c75956189101f9d3054`. The latest [field results and download](../../docs/public/online-pizzeria-21-3/README.md) identify the exact 21.3 archive.

## Hosted rooms

The client archive retains the original 21.2 Host worker. On the shared meeting VPS, the separately deployed [worker change](hosted-room-worker.patch) allows the service owner to enroll one additional exact client build alongside the primary build. All participants in a room must present the same build. The rehearsal checked the actual service and signed enrollments. The primary 21.2 BUILD SHA-256 was `771e594027c06fc18c7382f037c76f1c2036f8d075d73b37a79f65e9f5e1c53c`, the additional 21.3 BUILD SHA-256 was `f184ecd64a8310d5b7b5cb71c356148aed15334a31faf1647f5db42251b64365`, and the deployed worker SHA-256 was `9daa1c5323b38a4fdce4aa64360f2712b5d05c142611bac320589ad32f88a278`. Players use the ordinary Mac launcher and room code.

## Rebuild the downloadable archive

From the repository root with the original 21.2 archive in the current folder, run:

```sh
python3 source/online-pizzeria-21-3/rebuild_21_3.py Radik_Online_Pizzeria_21.2_Mac_arm64.tar.gz source/online-pizzeria-21-3 Radik_Online_Pizzeria_21.3-r05_Mac_arm64.tar.gz
```

Choose an unused output name. The script checks the original donor, the exact delta, member modes and the SHA-256 of the final archive. The verified reconstruction used Python 3.14.5 and zlib 1.2.12.
