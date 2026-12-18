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
`develop` accepts everything else (plus `main` after a hotfix).

### Day to day

```bash
# start a feature
git switch develop && git pull
git switch -c feature/parking-sensors

# ... commit ...

git push -u origin feature/parking-sensors
# open a pull request into develop
```

### Releasing

```bash
git switch -c release/1.0.0 develop
# bump versions, final fixes, then open a PR into main
# after it is merged:
git switch main && git pull
git tag -a v1.0.0 -m "v1.0.0"
git push origin v1.0.0
# and merge main back into develop
git switch develop && git merge --no-ff main && git push
```

A hotfix works the same way, starting from `main` instead of `develop`.

## Commit messages (Conventional Commits)

```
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

```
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
