---
name: gwf
description: "Compatibility alias for $wf during the WF migration. Route any $gwf command or argument to its identical $wf form."
disable-model-invocation: true
---

# GWF compatibility alias

`$gwf` is supported for one release cycle only. Read `../wf/SKILL.md` and
replace the command prefix with `$wf`; preserve every subcommand and argument
unchanged. The `wf` router is the sole implementation source.

Do not add behavior, state, or a second command map here.
