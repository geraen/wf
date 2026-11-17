# WF Tool Policy

Use the smallest reliable tool for the phase.

## Documentation tools

Use official docs or local docs first. If Context7 or another docs tool is unavailable, say so and use the next reliable source. Mark API assumptions as unverified when no source is available.

## Commands

Run local checks that the project already supports. Do not install missing tools automatically. If a missing tool blocks progress, report the exact command that would install it and ask for confirmation.

## Long-running work

For autonomous loops, keep visible status updates and stop at the configured retry limit instead of spinning indefinitely.
