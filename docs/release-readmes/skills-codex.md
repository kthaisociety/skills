# KTHAIS skills for Codex

This repo is the Codex build of the KTHAIS skills. It is generated, so don't edit it here. What the skills are, and how to change them, lives in [kthaisociety/skills](https://github.com/kthaisociety/skills).

It holds one marketplace, `ais-codex`, with two plugins: `ais` and `ais-max`. Install `ais` first. `ais-max` builds on it.

## Install

Add the marketplace once:

```
codex plugin marketplace add kthaisociety/skills-codex
```

Then install the plugins:

```
codex plugin add ais@ais-codex
codex plugin add ais-max@ais-codex
```

Skip the second install if you only want `ais`.

## Update

Refresh the marketplace, then install each plugin again to pick up the new version:

```
codex plugin marketplace upgrade ais-codex
codex plugin add ais@ais-codex
codex plugin add ais-max@ais-codex
```

Unconfirmed: Codex's help describes `marketplace upgrade` as refreshing the marketplace snapshot, but doesn't say whether an installed plugin updates by itself or needs the `plugin add` again. If an update doesn't show up, run `codex plugin remove ais@ais-codex`, then add it again.

## Uninstall

Remove `ais-max` first, since it builds on `ais`, then the marketplace:

```
codex plugin remove ais-max@ais-codex
codex plugin remove ais@ais-codex
codex plugin marketplace remove ais-codex
```
