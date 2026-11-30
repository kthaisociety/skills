# ADR-0014: The release publishes with a GitHub App of its own, keyed only in this repo

**Decision:** The release workflow MUST get its token for `skills-claude`, `skills-codex` and `skills-agy` from a GitHub App that is installed on those three repos and nothing else, whose client ID and private key are the repository secrets `SKILLS_APP_CLIENT_ID` and `SKILLS_APP_PRIVATE_KEY` in this repo, and MUST NOT take them from org secrets.

**Reason:** Reusing the org's `kthais-release` App was weighed and lost. Its key is the org secret `RELEASE_APP_PRIVATE_KEY`, shared with every app repo that releases. Any repo that can read an App's key can mint a token for every repo the App is installed on, so installing `kthais-release` on the release repos would let a workflow in any app repo push to the repos members install skills from. That widens the reach of one leaked key, or one bad workflow, from an app's own releases to code that runs in every member's agent. A dedicated App with repo secrets follows the org's own pattern for a key that must stay in one repo, `kthais-deploy`, which keeps `DEPLOY_APP_*` in `deployments` and never in org secrets. The `SKILLS_` prefix keeps the names apart from `kthais-release`'s `RELEASE_APP_*`.

**Consequence:** An org admin creates the App by hand, with contents write and nothing more, installs it on the three release repos only, sets the two secrets on this repo only, and lists it in `kthaisociety/infrastructure`'s `docs/bot-accounts.md` beside the org's other Apps. Installing the App on another repo, sharing its key as an org secret, or pointing the workflow at `kthais-release` or any other App's secrets breaks this record. The workflow asks the token for contents write alone, so a later permission added to the App doesn't reach the release run.

**Scope:** `.github/workflows/release.yml`, the "Get a token from the GitHub App" step

**Date:** 2026-11-30
