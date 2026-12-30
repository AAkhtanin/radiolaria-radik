# Mac fee module source

This supplement provides editable WebAssembly text for the 95-byte module in the Mac package. The module is inherited unchanged from Green M2.24. The text was reconstructed from the distributed bytes on 30 December 2026. It reproduces the module exactly with Wasmtime 48.0.0. It does not purport to be the original author's text. The source and comparison script are distributed under the GNU Affero General Public License, version 3, included in the project and both platform source downloads.

## Compare the module offline

Use a separate Python environment with the Wasmtime 48.0.0 Python package. The Mac distribution includes the wheel for Apple silicon under Mac_client/candidate/support/wheels. Verify the Mac ZIP against the release checksum first. Keep this directory intact and run the command below from it, supplying the path to the original downloaded ZIP.

    python3 -B check_fee.py /path/to/Green-M3.0-Preview-1-Mac-arm64.zip

The comparison compiles the text in memory and compares every byte to the packaged module. It does not install Green or run the module. Expected SHA-256

    b20c985ea8ba555537a2e24b1e31b849b68e58b6563932e2b9a6f414b72e96ea

The module exports one function named transform. Its input and output are i32 values. It retains the original integer operations, unsigned division, and fee bounds. Reproducing this one module says nothing about transaction execution, application approval, or a public service.
