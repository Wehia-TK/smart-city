# 0012. Trivy for dependency, image, IaC and secret scanning

- **Status:** Accepted
- **Date:** 2026-12-18
- **Deciders:** project team

## Context and problem

The project has Python and Dart dependencies, a container image, Terraform code, Dockerfiles and
workflows, all of which can carry known vulnerabilities or insecure configuration. We want one
scanner in CI that covers all of them and reports into GitHub's Security tab.

## Decision drivers

- One tool for dependencies, images, infrastructure code and secrets
- Free and open source
- SARIF output for GitHub code scanning
- Usable locally with the same results as CI

## Options considered

1. **Trivy**
2. **Snyk** (free tier)
3. **Separate tools**: pip-audit, Grype, Checkov or tfsec, gitleaks

## Decision

We use **Trivy** in four modes:

| Mode | Scans | When |
|---|---|---|
| `fs` | `requirements*.txt`, `pubspec.lock`, secrets in the tree | every pull request, weekly |
| `config` | Terraform, Dockerfile, Kubernetes-style YAML | every pull request touching them |
| `image` | the built API image | every build, and again before production |
| `sbom` | CycloneDX software bill of materials for each image | every build |

Builds fail on **HIGH or CRITICAL findings that have a fix available**. Accepted risks go into
`.trivyignore` with a reason and an expiry date. Results are uploaded as SARIF to code scanning.
CodeQL (GitHub default setup) covers source code analysis; Dependabot covers dependency updates.

## Consequences

**Good**

- One tool and one configuration for every artifact type
- The same command runs locally before pushing

**Bad, and what we do about it**

- Vulnerability databases change daily, so a build can fail with no code change; the weekly scan
  surfaces these early, and `.trivyignore` entries expire so exceptions are revisited

## Pros and cons of the options

### Snyk

- Good: rich fix advice
- Bad: account and token needed; free tier limits

### Separate tools

- Good: best-of-breed per area
- Bad: several configurations, formats and versions to maintain

## Links

- [SECURITY.md](../../SECURITY.md)
- [DevOps plan, phase 5](../devops-plan.md)
