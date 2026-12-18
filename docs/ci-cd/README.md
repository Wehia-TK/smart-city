# CI/CD

Pipelines, releases and the branching model. Workflows live in
[`.github/workflows/`](../../.github/workflows/).

## Contents

| Document | Status | Covers |
|---|---|---|
| [`pipelines.md`](pipelines.md) | CI written (phase 5); CD in phase 6 | Every workflow, its triggers and jobs, required checks, with a flowchart |
| [`release-process.md`](release-process.md) | Written | Release and hotfix step by step, branches, promotion to production |

## Workflows today

| Workflow | Runs on | Does |
|---|---|---|
| `ci.yml` | every pull request, pushes to `develop`/`main` | Runs the backend, frontend, firmware and Terraform pipelines for the parts that changed; `ci-passed` gate |
| `security-trivy.yml` | every pull request, pushes, weekly | Trivy fs and config scans, SARIF to the Security tab |
| `conventions.yml` | every pull request | Gitflow branch targets, Conventional Commit title and commits |
| `actions-lint.yml` | changes under `.github/` | actionlint and zizmor (workflow security audit) |
| `docs.yml` | changes to Markdown | markdownlint and an internal link check |
| `release.yml` | `release/*` or `hotfix/*` merged into `main` | Tags `vx.y.z` and publishes a GitHub Release with git-cliff notes |
| CodeQL (GitHub default setup) | pushes and pull requests | Code scanning for Python, JavaScript and Actions |
| Dependabot | weekly, and on new advisories | Grouped update pull requests into `develop` |

## Branching model

```mermaid
gitGraph
  commit id: "v0.x"
  branch develop
  checkout develop
  commit id: "chore: gitflow"
  branch feature/parking
  checkout feature/parking
  commit id: "feat(parking)"
  checkout develop
  merge feature/parking id: "squash" type: HIGHLIGHT
  branch release/1.0.0
  checkout release/1.0.0
  commit id: "docs(release): changelog"
  checkout main
  merge release/1.0.0 tag: "v1.0.0"
  checkout develop
  merge main id: "back-merge"
```

The full rules are in [CONTRIBUTING.md](../../CONTRIBUTING.md) and
[ADR 0002](../adr/0002-gitflow-and-conventional-commits.md).
