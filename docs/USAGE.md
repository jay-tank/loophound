# loophound — usage

## What it detects

loophound walks each file's AST and looks for database work happening once per
loop iteration.

**NP001 — query inside a loop (blocker).** A call inside a `for` / `while` /
comprehension whose attribute chain reaches the ORM through an anchor
(`.objects`, `.query`, `session`) and ends in a query method
(`get`, `filter`, `all`, `first`, `count`, `exists`, `values`, `annotate`,
`aggregate`, `select_related`, `prefetch_related`, `scalars`, `execute`,
`one`, …). Also fires on the ORM-only methods `filter_by`, `select_related`,
`prefetch_related` even without an explicit anchor.

Examples flagged:
```python
for i in ids:
    User.objects.get(id=i)                 # Django
    User.query.get(i)                      # Flask-SQLAlchemy
    db.session.execute(stmt(i))            # SQLAlchemy
[session.query(User).get(i) for i in ids] # in a comprehension
```

**NP002 — related collection on the loop variable (warning).** A
`loopvar.<relation>.<method>()` where the method is a collection accessor
(`all`, `filter`, `select_related`, `prefetch_related`, `values`,
`values_list`) and the receiver root is the loop's own variable.

```python
for u in users:
    u.orders.all()        # reverse-relation N+1
```

## Files scanned

`.py` files only. These directories are skipped: `.git`, `node_modules`,
`vendor`, `dist`, `build`, `.venv`, `venv`, `__pycache__`, `.tox`,
`.mypy_cache`, and `migrations`.

## Flags

| Flag | Purpose |
| :--- | :--- |
| `--strict` | NP002 warnings also fail the run (exit 1) |
| `--json` | Machine-readable output |
| `--no-color` | Disable ANSI color |
| `--version` | Print version |
| `-h`, `--help` | Show help |

Pass `-` (or no path) to read source from stdin.

## Exit codes

- `0` — clean (and, without `--strict`, no NP001 blockers)
- `1` — an NP001 blocker, or any finding under `--strict`
- `2` — usage error (bad flag, missing path, empty stdin)

## Suppressing false positives

Add an inline comment on the flagged line:

```python
Order.objects.get(id=oid)  # loophound:ignore
```

## Known limitations

- **No cross-function analysis.** An N+1 hidden inside a helper called from the
  loop isn't seen (roadmap).
- **Can't judge scale.** A deliberate query in a tiny fixed loop is still
  flagged; suppress it.
- **Shape, not counts.** Being static, it detects the per-iteration query
  pattern, not the real query count a runtime profiler would measure.
