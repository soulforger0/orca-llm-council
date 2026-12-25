# ADR Format

Store Architecture Decision Records in `docs/adr/`, numbered sequentially (`0001-slug.md`, `0002-slug.md`). Create the directory only when the first ADR is written.

## Template

```md
# {Decision stated as a fact}

{One short paragraph: the situation, what was decided, and why.}
```

Add optional sections only when needed:

- `status:` frontmatter (`proposed`, `accepted`, `deprecated`, `superseded-by: 0007`)
- **Alternatives** when rejected options will likely be proposed again
- **Consequences** when a non-obvious downstream effect could trip a future change

## Write an ADR only when all three hold

1. Reversal is expensive.
2. A future reader would not guess the reason from the code alone.
3. A real trade-off was made.
