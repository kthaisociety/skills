# KTHAIS skills for Antigravity

This repo is the Antigravity build of the KTHAIS skills. It is generated, so don't edit it here. What the skills are, and how to change them, lives in [kthaisociety/skills](https://github.com/kthaisociety/skills).

It holds two plugins, in the folders `ais` and `ais-max`. Install `ais` first. `ais-max` builds on it.

## Install

Each plugin sits in a subfolder of this repo, so install it from that folder's URL:

```
agy plugin install https://github.com/kthaisociety/skills-agy/tree/master/ais
agy plugin install https://github.com/kthaisociety/skills-agy/tree/master/ais-max
```

If the URL install fails, clone this repo and install from the folders:

```
git clone https://github.com/kthaisociety/skills-agy
agy plugin install ./skills-agy/ais
agy plugin install ./skills-agy/ais-max
```

Check the result with `agy plugin list`.

## Update

Unconfirmed: Antigravity's docs list no update command for plugins. To update, uninstall each plugin and install it again from the same URL or folder:

```
agy plugin uninstall ais-max
agy plugin uninstall ais
```

Then repeat the install steps above, with a fresh `git pull` first if you installed from a clone.

## Uninstall

Remove `ais-max` first, since it builds on `ais`:

```
agy plugin uninstall ais-max
agy plugin uninstall ais
```

Check with `agy plugin list` that both are gone. `agy plugin uninstall` reports success even for a name that isn't installed, so a typo looks like it worked. If you installed from a clone, you can delete the `skills-agy` folder afterwards.
