# CONTEXT.md Format

`CONTEXT.md` is a project glossary and nothing else: chosen domain terms, one crisp definition each. No specs, implementation notes, or scratch text.

## Shape

```md
# {Project or Domain Name}

{One sentence describing the domain scope.}

## Terms

**Deal**
One negotiated agreement with one sponsor, containing its deliverables.
Not: "campaign", "contract", "engagement"
```

## Rules

- One canonical term per concept; put banned synonyms on the `Not:` line.
- Keep definitions to one or two sentences stating what the thing is, not behavioral code logic.
- Include domain terms only; exclude generic engineering words (`retry`, `handler`, `cache`).
- Create lazily when the first domain term is settled.
- For multi-domain repositories, add a root `CONTEXT-MAP.md` mapping each bounded context to its folder and shared IDs.
