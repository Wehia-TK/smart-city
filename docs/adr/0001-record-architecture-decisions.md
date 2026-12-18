# 0001. Record architecture decisions

- **Status:** Accepted
- **Date:** 2026-12-18
- **Deciders:** project team

## Context and problem

Smart Compound spans a Flutter app, a Flask API, ESP32 firmware, custom hardware and, from now
on, Azure infrastructure and pipelines. Many decisions (which Azure services, how environments are
split, how releases work) are made in conversations and lost. Examiners and future contributors
need to know not only *what* was built but *why*, and what we gave up.

## Decision drivers

- Decisions must be explainable in the project report and defence
- Low overhead: writing one must take minutes, not hours
- Versioned with the code and reviewed like code

## Options considered

1. **ADRs in the repository** (Markdown, MADR format)
2. **A design document** updated over time
3. **No formal record**; rely on commit messages and chat

## Decision

We record every significant decision as an ADR in `docs/adr/`, using the
[MADR](https://adr.github.io/madr/) format, numbered in order and never deleted. A decision is
"significant" if it changes the architecture, adds or removes a service or tool, or changes how
the team works.

## Consequences

**Good**

- Each decision has its context and trade-offs in one place, next to the code it affects
- New ADRs go through pull requests, so decisions are reviewed
- The report can cite ADRs directly

**Bad, and what we do about it**

- Some extra writing per decision; the template keeps it short
- ADRs can drift from reality; a changed decision gets a new ADR that supersedes the old one

## Links

- [ADR index and how to write one](README.md)
