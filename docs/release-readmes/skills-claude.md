# KTHAIS skills for Claude Code

This repo is the Claude Code build of the KTHAIS skills. It is generated, so don't edit it here. What the skills are, and how to change them, lives in [kthaisociety/skills](https://github.com/kthaisociety/skills).

It holds one marketplace, `ais-claude`, with two plugins: `ais` and `ais-max`. Install `ais` first. `ais-max` builds on it.

## Install

Add the marketplace once:

```
claude plugin marketplace add kthaisociety/skills-claude
```

Then install the plugins:

```
claude plugin install ais@ais-claude
claude plugin install ais-max@ais-claude
```

Restart Claude Code after installing. Skip the second install if you only want `ais`.

## Update

Refresh the marketplace, then update each plugin you installed:

```
claude plugin marketplace update ais-claude
claude plugin update ais@ais-claude
claude plugin update ais-max@ais-claude
```

Restart Claude Code to apply the update.

## Uninstall

Remove `ais-max` first, since it builds on `ais`, then the marketplace:

```
claude plugin uninstall ais-max@ais-claude
claude plugin uninstall ais@ais-claude
claude plugin marketplace remove ais-claude
```

Restart Claude Code to finish.
