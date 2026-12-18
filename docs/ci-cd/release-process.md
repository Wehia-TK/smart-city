# Release process

Gitflow with Conventional Commits ([ADR 0002](../adr/0002-gitflow-and-conventional-commits.md),
[CONTRIBUTING.md](../../CONTRIBUTING.md)). Production only ever runs an image that staging ran
first ([ADR 0011](../adr/0011-build-once-promote-by-tree-sha.md)).

## Branches

```mermaid
gitGraph
  commit id: "v1.0.0" tag: "v1.0.0"
  branch develop
  checkout develop
  commit id: "chore: start 1.1"
  branch feature/iot-hub
  checkout feature/iot-hub
  commit id: "feat(api): iot hub"
  commit id: "feat(firmware): mqtt"
  checkout develop
  merge feature/iot-hub id: "squash #12" type: HIGHLIGHT
  branch release/1.1.0
  checkout release/1.1.0
  commit id: "docs(release): changelog"
  checkout main
  merge release/1.1.0 tag: "v1.1.0"
  checkout develop
  merge main id: "back-merge"
  checkout main
  branch hotfix/1.1.1
  checkout hotfix/1.1.1
  commit id: "fix(api): gate timeout"
  checkout main
  merge hotfix/1.1.1 tag: "v1.1.1"
  checkout develop
  merge main id: "back-merge 1.1.1"
```

| Branch | From | Into | Merge | Deploys |
|---|---|---|---|---|
| `feature/*`, `fix/*`, `docs/*`, `chore/*`, `refactor/*`, `test/*`, `ci/*` | `develop` | `develop` | squash (the PR title becomes the commit) | staging, after the merge |
| `release/x.y.z` | `develop` | `main` | merge commit | staging on every push (release candidate), production once tagged |
| `hotfix/x.y.z` | `main` | `main`, then back into `develop` | merge commit | staging on push, production once tagged |

Every pull request needs `conventions`, `ci-passed` and `trivy` to pass and its review threads
resolved. Approvals are set to 0 until the project is graded (plan step 9.4).

## Cutting a release

```mermaid
sequenceDiagram
  autonumber
  actor Dev
  participant GH as GitHub
  participant CDs as CD staging
  participant Rel as release.yml
  participant CDp as CD production

  Dev->>GH: branch release/1.1.0 from develop, commit the changelog (git-cliff)
  GH->>CDs: push → build image (tag = tree SHA), scan, SBOM, push, deploy staging
  Dev->>Dev: test staging
  Dev->>GH: PR release/1.1.0 → main, merge (merge commit, same tree)
  GH->>Rel: pull_request closed + merged
  Rel->>GH: tag v1.1.0, GitHub Release with notes
  Rel->>CDp: workflow_dispatch on v1.1.0
  CDp->>CDp: tree SHA of v1.1.0 = tree SHA staging ran
  CDp->>CDp: find that image by tag, re-scan, deploy by digest
  Dev->>GH: PR main → develop (back-merge)
```

Steps:

1. `git switch develop && git pull && git switch -c release/1.1.0`
2. Write the changelog: `git cliff --unreleased --tag v1.1.0 --prepend CHANGELOG.md`, commit as
   `docs(release): changelog for 1.1.0`, push. Staging deploys the release candidate.
3. Test staging (during a test cycle, see [Terraform: test cycle](../infra/terraform.md#test-cycle)).
4. Open the pull request into `main`; merge with a merge commit once checks pass.
5. `release.yml` tags `v1.1.0`, publishes the release and starts `cd-production.yml`.
6. Open the back-merge pull request from the link in the job summary.

A hotfix is the same from `main`: `hotfix/1.1.1`, fix, PR into `main`, then back-merge.

## Why production cannot drift from staging

The production pipeline does not build. It computes `git rev-parse v1.1.0^{tree}`, which equals the
release branch head's tree because the merge commit adds no changes, and deploys the registry
image with that tag by digest. If `main` contains something staging never ran (a hotfix that was not
merged back), the trees differ, no image exists, and the deploy stops with an error instead of
shipping untested code.
