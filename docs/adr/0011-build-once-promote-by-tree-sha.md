# 0011. Build once and promote by git tree SHA

- **Status:** Accepted
- **Date:** 2026-12-18
- **Deciders:** project team

## Context and problem

If production builds its own image from `main`, production runs an artifact that was never
tested in staging: base images, dependencies or the build itself may differ. Best practice is to
build once and promote the same artifact. With Gitflow, though, the commit deployed to production
(the merge commit on `main`) is not the commit staging tested (the head of `release/x.y.z`), so
the commit SHA cannot identify "the image staging tested".

## Decision drivers

- Production runs byte-for-byte what staging ran
- No rebuilds in the production pipeline
- Works with Gitflow merge commits

## Options considered

1. **Tag images with the git tree SHA** (`git rev-parse HEAD^{tree}`)
2. Tag images with the commit SHA and look up the release branch head from the merge commit
3. Rebuild in the production pipeline

## Decision

The backend image is tagged with the **git tree SHA** of the commit it was built from. A tree SHA
identifies the exact file contents. When `release/x.y.z` is merged into `main` without other
changes, the merge commit's tree is identical to the release branch head's tree, so the
production pipeline computes the tree SHA of the tagged commit and deploys the image with that
tag **by digest**. If no image exists for that tree, the pipeline fails instead of building one.

The Flutter web build is the exception: it embeds the environment's API URL, so it is built per
environment from the same commit (see ADR 0005).

## Consequences

**Good**

- Production runs exactly the image that passed staging, its Trivy scan and its smoke tests
- Simple lookup; no extra metadata store

**Bad, and what we do about it**

- If `main` contains something the release branch did not (a hotfix not merged back), the trees
  differ and the production deploy fails; this is the intended guard, and the fix is to merge
  `main` into the release branch and let staging test it

## Links

- [0002. Gitflow branching and Conventional Commits](0002-gitflow-and-conventional-commits.md)
- [0005. Azure Static Web Apps](0005-azure-static-web-apps-for-the-web-app.md)
