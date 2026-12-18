# Contributing

This repo uses **Gitflow** for branches and **Conventional Commits** for commit messages.
Both are checked: locally by a commit-msg hook, and on every pull request by GitHub Actions.

## One-time setup

```bash
git config core.hooksPath .githooks
```

This turns on the commit-msg hook in `.githooks/`, which rejects a commit whose message is not a
Conventional Commit.

## Branches (Gitflow)

| Branch | Made from | Merges into | Purpose |
|---|---|---|---|
| `main` | - | - | What is released. Every merge into it is tagged (`v1.2.0`). Never commit to it directly. |
| `develop` | `main` | - | Integration branch. The next release is built up here. |
| `feature/<short-name>` | `develop` | `develop` | New work, for example `feature/azure-migration`. |
| `release/<version>` | `develop` | `main` and `develop` | Freezing a release: version bumps, last fixes, docs. For example `release/1.0.0`. |
| `hotfix/<version>` | `main` | `main` and `develop` | Urgent fix to what is released. For example `hotfix/1.0.1`. |

Also accepted for small work that branches from `develop`: `fix/<name>`, `docs/<name>`,
`chore/<name>`, `refactor/<name>`, `test/<name>`, `ci/<name>`.

Pull requests are checked against these rules: `main` only accepts `release/*` and `hotfix/*`, and
`develop` accepts everything else (plus `main` for the back-merge after a release or hotfix, and
`dependabot/*`).

### Branch protection

`main` and `develop` are protected by repository rulesets:

- no direct pushes, no force pushes, no branch deletion
- every change arrives through a pull request
- required checks must pass (`conventions`, and the CI checks for the parts that changed)
- open review conversations must be resolved before merging

Required approving reviews are set to 0 while the project is being graded by a small team; they
are switched on afterwards (see `docs/devops-plan.md`, step 9.4).

### How pull requests are merged

| Pull request | Merge method | Why |
|---|---|---|
| `feature/*`, `fix/*`, `docs/*`, `chore/*`, ... into `develop` | **Squash** | One Conventional Commit per change on `develop`; the PR title becomes the commit message, so it must be a Conventional Commit too |
| `release/*`, `hotfix/*` into `main` | **Merge commit** | Keeps the release branch's history and lets the back-merge into `develop` work cleanly |
| `main` into `develop` (back-merge) | **Merge commit** | Same reason |

Rebase merging is turned off, and merged branches are deleted automatically.

### Day to day

```bash
# start a feature
git switch develop && git pull
git switch -c feature/parking-sensors

# ... commit ...

git push -u origin feature/parking-sensors
# open a pull request into develop; its title is a Conventional Commit
```

### Releasing

Versions follow [Semantic Versioning](https://semver.org): a `feat` means a minor bump, a `fix`
a patch bump, and a `!` or `BREAKING CHANGE:` a major bump.

```bash
git switch develop && git pull
git switch -c release/1.0.0

# update the changelog from the Conventional Commits (https://git-cliff.org)
git cliff --tag v1.0.0 -o CHANGELOG.md
git commit -am "docs(release): changelog for v1.0.0"
git push -u origin release/1.0.0
# open a pull request into main and merge it with a merge commit
```

When the pull request is merged, the **Release** workflow tags `v1.0.0` on the merge commit and
publishes a GitHub Release with notes generated from the commits. Its job summary links to the
back-merge pull request (`main` into `develop`), which you then open and merge.

A hotfix works the same way, starting from `main` instead of `develop`, on a `hotfix/1.0.1` branch.

### Dependencies

Dependabot opens weekly grouped update pull requests against `develop` for Python, Dart and
GitHub Actions. Security updates arrive as soon as an advisory is published. Third-party actions
are pinned to full commit SHAs with the version in a comment; Dependabot keeps both up to date.

## Commit messages (Conventional Commits)

```text
<type>(<optional scope>)<optional !>: <description>

<optional body>

<optional footer, e.g. BREAKING CHANGE: ..., Refs: #12>
```

**Types**

| Type | Use for |
|---|---|
| `feat` | A new feature |
| `fix` | A bug fix |
| `docs` | Documentation only |
| `style` | Formatting, no code change |
| `refactor` | Code change that neither fixes a bug nor adds a feature |
| `perf` | Performance improvement |
| `test` | Adding or fixing tests |
| `build` | Build system, dependencies, Docker |
| `ci` | CI configuration |
| `chore` | Maintenance that fits nowhere else |
| `revert` | Reverting an earlier commit |

**Scopes used in this repo** (optional, but please use one when it fits): `api`, `app`, `devices`,
`gate`, `parking`, `firmware`, `hardware`, `pcb`, `model`, `infra`, `deps`, `docs`.

**Examples**

```text
feat(parking): show live spot states from the node sensors
fix(firmware): cut the servo signal after each move so idle servos cannot creep
docs(hardware): add the parking-node BOM
build(infra): add Terraform for Container Apps and PostgreSQL
feat(api)!: replace polling with IoT Hub direct methods

BREAKING CHANGE: nodes on the old firmware can no longer receive commands.
```

Rules: the description is lower-case, in the imperative ("add", not "added"), and has no full stop
at the end. Put `!` after the type or scope, or a `BREAKING CHANGE:` footer, for changes that break
existing clients or firmware.
