# DECISIONS.md Protocol

Use `docs/DECISIONS.md` only for durable architectural or product decisions.

## Entry format

```markdown
## DEC-YYYYMMDD-NN: <title>

Status: proposed | accepted | superseded | rejected
Date: YYYY-MM-DD
Owner: <human or agent>

### Context
<why the decision exists>

### Decision
<what was chosen>

### Consequences
<tradeoffs, follow-ups, migration notes>
```

## Rules

- Do not duplicate decisions in `PROJECT_CONTEXT.md`; summarize only the current outcome there.
- Supersede old decisions instead of deleting them.
- Keep recent active decisions in the main file. Archive only when the file becomes too large to scan.
