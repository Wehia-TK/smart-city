# Smart Compound documentation

Start here. Each folder has its own README listing what is in it.

## Project

| Document | What it covers |
|---|---|
| [System design](system-design.md) | Scope, devices, IoT Hub messaging, access control, data model, API |
| [Build plan](build-plan.md) | Feature phases and checkpoints for the application |
| [Hardware bill of materials](hardware-bom.md) | Parts and prices per station |
| [Demo guide](demo-guide.md) | How to run the professor demo |
| [DevOps plan](devops-plan.md) | Azure, Terraform, pipelines, security and documentation roadmap |

## Engineering

| Folder | What it covers |
|---|---|
| [`adr/`](adr/README.md) | Architecture decision records: every significant decision, why, and what it costs |
| [`architecture/`](architecture/README.md) | Azure architecture, environments, request and device flows, security, cost |
| [`ci-cd/`](ci-cd/README.md) | Every pipeline, the release process and Gitflow diagrams |
| [`infra/`](infra/README.md) | Terraform layout, modules, state and how to plan and apply |
| [`runbooks/`](runbooks/README.md) | Step-by-step operational procedures (deploy, rollback, secrets, devices) |

## Contributing

Branching, commit messages, reviews and releases are described in
[CONTRIBUTING.md](../CONTRIBUTING.md). Security reports go through [SECURITY.md](../SECURITY.md).

## Design and planning history

[`superpowers/`](superpowers/) holds the design specs and implementation plans written while
building the ESP32 barrier and access node.

## Writing documentation

- Markdown only, checked in CI by markdownlint and an internal link check.
- Diagrams are [Mermaid](https://mermaid.js.org) code blocks inside the Markdown, so they are
  versioned and reviewed like code. GitHub renders them.
- A decision that changes the architecture, the toolchain or how we work gets an ADR
  (see [`adr/README.md`](adr/README.md)).
