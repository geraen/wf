# GWF → WF migration

`$wf` is the primary command. All former GWF subcommands retain their behavior
under `$wf`; `$gwf` routes to the same `wf` router for one release cycle.

## Backup and rollback

- Backup: `/Users/geraen/Documents/gwf-pre-wf-2026-09-04.tar.gz`
- SHA-256: `b06fa69c4209b94a4d28e90dde29e81c79cc11d091697cee08469ef7b2f2c1f5`
- Verified before migration with `tar -tzf`.

To roll back, move the current package aside and restore the archive:

```sh
mv /Users/geraen/.hermes/skills/gwf /Users/geraen/.hermes/skills/wf-failed
tar -C /Users/geraen/.hermes/skills -xzf /Users/geraen/Documents/gwf-pre-wf-2026-09-04.tar.gz
```

Project artifacts remain under `.gwf/` and keep the v2 marker; this migration
does not rewrite active or archived project history.
