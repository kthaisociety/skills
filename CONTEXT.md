# KTHAIS skills

The source repo for the skills KTHAIS ships, and for the plugins built from them for each coding agent.

## Language

**ais**:
The base plugin, owned by this repo: `new-ticket`, `map-epic`, `pr-ticket`, `grill-docs` and `amend-pcr`.
_Avoid_: base skills, core plugin

**ais-max**:
The add-on plugin holding Max's kanban chain and extras, which needs **ais** installed and never repeats a skill **ais** holds.
_Avoid_: max plugin (that is the Custom-skills plugin), full plugin

**Seed**:
The one-time copy of a Custom-skills skill into **ais**, after which this repo alone edits it.
_Avoid_: import, fork

**Sync**:
A run of `scripts/sync-ais-max.py` that rebuilds **ais-max** from one Custom-skills release tag. The scheduled job runs it only when the newest Custom-skills release tag differs from the one **ais-max** records, and opens a PR for that tag.
_Avoid_: update, pull, mirror

**Release repo**:
A repo that holds only the built plugins for one agent, published from this repo.
_Avoid_: mirror, dist repo

**Plugin tree**:
The folder a build script writes for one agent, holding **ais** and **ais-max** each as a plugin of its own, ready to publish to that agent's **Release repo**.
_Avoid_: build output, dist

**Local install**:
A run of `install.sh` that copies one plugin's skills from a clone into one agent's skills folder, so a developer can try them before a release. Choosing **ais-max** copies **ais** too.
_Avoid_: link, symlink install

**Release tag**:
A `vX.Y.Z` tag marking a release, in this repo and on the commit each **Release repo** got for it. The next version counts from the highest one in this repo reachable from `main`.
_Avoid_: version tag

## Relationships

- **ais-max** depends on exactly one **ais**
- Each agent has exactly one **Release repo**, holding both **ais** and **ais-max**
- A build writes one **Plugin tree** per agent, and the check reads only that tree, never the source folders
- A **Release repo** holds one **Tree**, rebuilt for every release, with one version shared by its marketplace and both plugins
- A release gives every **Plugin tree** the same version, bumped from the last **Release tag** by the commit titles since it
- This repo gets a **Release tag** only after every **Release repo** carries it, so a **Release tag** here means all three published
- Every skill in **ais** came from one **Seed**; a **Sync** never touches **ais**
- A **Sync** replaces the base-file copies in `ais-max`'s `helper-skill` with the **ais** versions
- A **Local install** replaces or removes only the skill folders an earlier **Local install** wrote

## Example dialogue

> **Dev:** "Can a member install **ais-max** without **ais**?"
> **Maintainer:** "No. `architect-ticket` in **ais-max** calls `new-ticket`, and only **ais** ships that."

## Flagged ambiguities

- "max" named both the Custom-skills plugin and the add-on built here. Resolved: the add-on here is **ais-max**, and `max` means only the Custom-skills plugin.
