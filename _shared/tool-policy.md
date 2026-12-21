# WF Tool Policy

Use the smallest reliable tool for the phase.

## Documentation tools

Use official docs or local docs first. If Context7 or another docs tool is unavailable, say so and use the next reliable source. Mark API assumptions as unverified when no source is available.

## Commands

Run local checks that the project already supports. A missing executable
provided by the project's locked dependencies (including dev dependencies such
as test runners, linters and compilers) is a checkout setup step. Use the
[worktree dependency procedure](phase-lifecycle.md#worktree-dependency-isolation)
to install the locked dependencies in the checkout that will run the check, then
continue without asking. This applies to clean verification and integration
checkouts even if those checks already passed in a prototype checkout.

If the check still requires a tool that is not available from the project's
existing locked dependencies or the current environment, follow the
[consent policy](consent-policy.md#tier-c-explicit-confirmation-required) before
installing it separately. If it blocks progress, report the missing tool and
the exact proposed installation command.

## Long-running work

For autonomous loops, keep visible status updates and stop at the configured retry limit instead of spinning indefinitely.
