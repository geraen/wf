# WF Tool Policy

Use the smallest reliable tool for the phase.

## Documentation tools

Use official docs or local docs first. If Context7 or another docs tool is unavailable, say so and use the next reliable source. Mark API assumptions as unverified when no source is available.

## Commands

Run local checks that the project already supports. Set up existing locked
dependencies in the checkout that will run the check under the
[consent policy](consent-policy.md#tier-a-automatic) and its worktree isolation
procedure. This includes executables supplied by locked dev dependencies.

For a missing tool outside that authorization, request confirmation before
installing it separately under the [Tier C policy](consent-policy.md#tier-c-explicit-confirmation-required).
If it blocks a check, report the missing tool and the proposed installation command.

## Long-running work

For autonomous loops, keep visible status updates and stop at the configured retry limit instead of spinning indefinitely.
