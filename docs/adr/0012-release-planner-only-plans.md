# ADR-0012: The release workflow orders the steps, and its scripts plan and publish

**Decision:** `.github/workflows/release.yml` MUST decide the order of a release run and whether it goes on, and the scripts it calls MUST each do one job for it: `scripts/plan-release.py` works out the version, and `scripts/publish-release.py` publishes one built tree to one release repo or writes the release notes.

**Reason:** One `scripts/release.py` that runs every step, with the workflow calling it once, was weighed and lost. It would put the branch guard, the dry-run stop and the summary under test, but each of those is one line of shell, and their tests would mostly test fakes of git, the test suite and the three build scripts. Writing the publish as shell steps in the workflow was weighed and lost too. Replacing a release repo's files, skipping a repo that already has the tag and stopping on a rejected push can each delete or overwrite a published release, and only a script can test those rules against real git before a real release runs them.

**Consequence:** The branch guard, the dry-run stop, the settings check, the App token, the queueing of runs, the summary, and this repo's tag and release have no automated tests, and a change to them is checked by starting the workflow by hand. The publish script never builds, checks, gets a token or touches this repo's tags, and one call publishes to one release repo. A script that runs the builds or the checks, loops over the release repos, or decides whether the run goes on breaks this record.

**Scope:** `.github/workflows/release.yml`, `scripts/plan-release.py`, `scripts/publish-release.py`

**Date:** 2026-11-27
