# Architecture decision records

An architecture decision record (ADR) captures one significant decision: the context, the options
we looked at, what we chose, and what that choice costs us. ADRs are never deleted; a decision
that changes gets a new ADR that supersedes the old one.

We use the [MADR](https://adr.github.io/madr/) format. See [0001](0001-record-architecture-decisions.md).

## Index

| ADR | Title | Status |
|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted |
| [0002](0002-gitflow-and-conventional-commits.md) | Gitflow branching and Conventional Commits | Accepted |
| [0003](0003-public-repository.md) | Public repository | Accepted |
| [0004](0004-azure-container-apps-for-the-api.md) | Azure Container Apps for the API | Accepted |
| [0005](0005-azure-static-web-apps-for-the-web-app.md) | Azure Static Web Apps for the Flutter web app | Accepted |
| [0006](0006-postgresql-flexible-server-shared.md) | PostgreSQL Flexible Server, one shared server with a database per environment | Accepted |
| [0007](0007-azure-iot-hub-for-the-esp32-nodes.md) | Azure IoT Hub (Free) for the ESP32 nodes | Accepted |
| [0008](0008-terraform-layout-and-remote-state.md) | Terraform layout: modules, platform root, environment roots, remote state | Accepted |
| [0009](0009-github-oidc-to-azure.md) | GitHub OIDC to Azure instead of stored credentials | Accepted |
| [0010](0010-shared-platform-for-staging-and-production.md) | One shared platform for staging and production | Accepted |
| [0011](0011-build-once-promote-by-tree-sha.md) | Build once and promote by git tree SHA | Accepted |
| [0012](0012-trivy-for-security-scanning.md) | Trivy for dependency, image, IaC and secret scanning | Accepted |
| [0013](0013-git-cliff-for-changelog-and-release-notes.md) | git-cliff for changelog and release notes | Accepted |

## Writing a new ADR

1. Copy [`0000-template.md`](0000-template.md) to `NNNN-short-title.md` with the next number.
2. Fill it in with status **Proposed** and open a pull request (`docs(adr): ...`).
3. Discuss in the pull request. When it is merged, change the status to **Accepted**.
4. Add it to the index above.

To replace a decision, write a new ADR, set the old one's status to
**Superseded by `NNNN`**, and link back from the new one.
