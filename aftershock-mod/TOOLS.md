# Tool notes

## Empire City checkpoint | 2026-12-24

The ec_ scripts read staged originals and verified caches. Start with [the command sequence](research/EC_REPORT.md#reproduce-from-aftershock-mod). [Output directory](exports/empire/scene/) · [Sector catalogue](reports/empire/catalog/resources.sqlite)

## Isolated RPCS3 gameplay testing

- Use `python tools/prepare_isolated_runtime.py --verify-only` to confirm the existing portable copy. Do not overwrite it; preserve it first if a rebuild is ever needed.
- `tools/Start-Isolated-InFamous.ps1` launches the original disc from the isolated working directory with a visible window. `-Preview` checks paths without starting RPCS3.
- `tools/verify_isolated_runtime.ps1` checks the two protected original archive fingerprints, identifies a running RPCS3 by executable path, and records isolated log metadata.
- Gameplay instructions and limits: [GAMEPLAY-TEST.md](tools/GAMEPLAY-TEST.md). The existing C18 Ghidra project and research remain untouched; do not start collision or broad reverse-engineering work as part of environment setup.

## Optional Ghidra setup

Launch Ghidra from your own installation. If you use GhidraMCP, select a compatible extension in the extension manager and verify its settings locally. Keep projects outside Git.
