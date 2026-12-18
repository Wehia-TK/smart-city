# 0003. Public repository

- **Status:** Accepted
- **Date:** 2026-12-18
- **Deciders:** project team

## Context and problem

The repository was private on a free GitHub account. On that plan GitHub does not offer, for
private repositories: branch protection or rulesets, deployment environments and environment
secrets, required reviewers on deployments, code scanning results, or secret scanning push
protection. Our DevOps plan depends on all of them.

## Decision drivers

- Staging and production environments with their own secrets and deployment rules
- Enforced branch protection (no force pushes, pull requests and checks required)
- Security scanning results visible in GitHub
- No recurring cost

## Options considered

1. **Make the repository public**
2. **GitHub Pro** (free through the GitHub Student Developer Pack), repository stays private
3. **Stay private on Free** and enforce conventions by discipline only

## Decision

We made the repository **public** on 2026-12-18.

Before doing so we scanned the full history (all branches and tags, 100 commits) with gitleaks
and checked that no `.env`, `config.h` or key file had ever been committed. No secrets were found.
Device keys, Wi-Fi credentials and cloud secrets live only in ignored local files, GitHub
environment secrets and Azure Key Vault.

## Consequences

**Good**

- Every governance and security feature in the plan is available at no cost
- The project can be shown to examiners and employers directly

**Bad, and what we do about it**

- Everything committed is public, including history; secret scanning with push protection blocks
  most accidental leaks, and `.gitignore` covers local config files
- Demo credentials in the seed data are visible; the API refuses to start in staging or
  production with the demo signing secret (DevOps plan, step 3.3)

## Pros and cons of the options

### GitHub Pro

- Good: keeps the code private
- Bad: still no required reviewers on deployment environments, and no code scanning results,
  for private repositories

### Stay private on Free

- Good: nothing to change
- Bad: no environments, no enforcement; most of the plan would be documentation only

## Links

- [SECURITY.md](../../SECURITY.md)
- [0002. Gitflow branching and Conventional Commits](0002-gitflow-and-conventional-commits.md)
