# 0002. Gitflow branching and Conventional Commits

- **Status:** Accepted
- **Date:** 2026-12-18
- **Deciders:** project team

## Context and problem

Until now all work went straight to `main`, and `main` deployed automatically to Vercel. Commit
messages had no common format. We are adding a staging and a production environment, and we want
a release history that can be read, versioned and turned into release notes automatically.

## Decision drivers

- Staging and production need separate, predictable sources (D5 in the DevOps plan)
- Release notes and version numbers should come from the history, not be written by hand
- The convention must be enforceable by tools, not only by discipline

## Options considered

1. **Gitflow** (`main`, `develop`, `feature/*`, `release/*`, `hotfix/*`) + **Conventional Commits**
2. **GitHub Flow** (only `main` and short-lived branches) + Conventional Commits
3. **Trunk-based** development with feature flags

## Decision

We use **Gitflow** with **Conventional Commits**:

- `develop` is the integration branch and deploys to **staging**
- `main` holds released code only; a merged `release/x.y.z` or `hotfix/x.y.z` is tagged `vx.y.z`
  and deploys to **production**
- every commit message and pull request title is a Conventional Commit
  (`feat(parking): ...`, `fix(firmware): ...`)

Enforcement: a `commit-msg` hook locally, and the `conventions` workflow on every pull request
(branch targets, PR title, every commit). Feature pull requests are squash-merged so `develop`
gets one Conventional Commit per change; release and hotfix pull requests use merge commits.

The existing 49 commits were reworded to Conventional Commits on 2026-12-18 (one-time history
rewrite, before branch protection was turned on).

## Consequences

**Good**

- Two long-lived branches map directly onto the two environments
- Versions (SemVer) and the changelog are derived from commit types
- Branch names and messages are checked automatically

**Bad, and what we do about it**

- More ceremony than GitHub Flow for a small team; mitigated by documented commands in
  CONTRIBUTING.md and automation of tagging and release notes
- Release branches can diverge; hotfixes are always merged back into `develop`

## Pros and cons of the options

### GitHub Flow

- Good: simplest; one long-lived branch
- Bad: no natural place for a staging environment that is ahead of production

### Trunk-based

- Good: fastest integration
- Bad: needs feature flags and strong automated testing we do not have yet

## Links

- [CONTRIBUTING.md](../../CONTRIBUTING.md)
- [0011. Build once and promote by git tree SHA](0011-build-once-promote-by-tree-sha.md)
- [0013. git-cliff for changelog and release notes](0013-git-cliff-for-changelog-and-release-notes.md)
