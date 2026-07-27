# loophound examples

- `bad_queries.py` — three N+1 patterns: a `.objects.get()` inside a `for` loop
  (NP001), a `author.books.all()` related lookup per iteration (NP002), and a
  `session.query(...).get()` inside a comprehension (NP001).
- `good_queries.py` — the same work without N+1: a single `filter(id__in=...)`,
  a database-side `annotate(Count(...))`, and one `IN` query.

Try it:

```bash
loophound examples/bad_queries.py     # -> findings, exit 1
loophound examples/good_queries.py    # -> clean, exit 0
```
