#!/usr/bin/env python3
"""Publish one built plugin tree to one release repo, or write the release notes. No extra packages.

The release workflow .github/workflows/release.yml calls this once per
release repo, then once for the notes. The workflow decides the order and
whether the run goes on (ADR-0012).

Usage:
    python3 scripts/publish-release.py publish TREE REPO VERSION
    python3 scripts/publish-release.py notes LAST_TAG SOURCE_TAG
"""

import sys
from pathlib import Path

ROOT = Path(__file__).absolute().parent.parent

KEPT = ("README.md", "LICENSE", ".github")
"""The paths at a release repo's root that a publish never changes. A
maintainer writes them by hand in the release repo."""


class PublishError(Exception):
    """A publish stopped before it finished. The message names the release
    repo and says why, in one line a maintainer can act on."""


def publish(tree, repo, version):
    """Publish tree to repo as release version, and tag it.

    tree: Path, required. A built plugin tree, such as ROOT / ".claude-build".
    repo: str, required. Any git URL or local path git can clone from and
        push to. The caller sets up credentials, so a URL never needs a
        token in it.
    version: str, required. "X.Y.Z" with no leading v. The tag is "vX.Y.Z".

    Returns "published" when it pushed the tag, or "skipped" when repo
    already had the tag.

    - When repo already has the tag, it returns "skipped" and changes
      nothing, wherever the tag points.
    - Otherwise it works on repo's default branch, read from repo and never
      assumed. The branch afterwards holds every file and folder of tree,
      byte for byte, plus each KEPT path exactly as the branch had it, and
      nothing else. A KEPT path the branch didn't have stays absent.
    - It records that as one new commit on the branch, titled
      "Release vX.Y.Z". When the branch already matched, as on a rerun after
      the branch push went through and the tag push didn't, it makes no
      commit and the tag goes on the branch's current commit.
    - It pushes the branch, never with force, and then the tag, pointing at
      the commit it pushed.

    Raises PublishError, naming repo, before it pushes anything when:
    - version isn't "X.Y.Z" with X, Y and Z non-negative integers;
    - tree isn't a folder, or holds a KEPT path at its root;
    - git can't clone or list repo, or repo has no commit on a default
      branch.
    Raises PublishError, naming repo, when repo rejects the branch push, as
    when its branch moved past the commit it cloned. The tag is then not
    pushed.

    Writes only to repo, and to a temporary folder it removes before it
    returns or raises. Never touches this repo or tree.
    """
    raise NotImplementedError


def release_notes(last_tag, source_tag, repo=ROOT):
    """Return the Markdown notes for the release of repo's HEAD.

    last_tag: str | None, required. The release tag this release counts
        from, as plan-release.py reports it, such as "v1.2.0", or None on
        the first release.
    source_tag: str, required. The Custom-skills tag ais-max came from, as
        plan-release.py reports it, such as "v2.1.0".
    repo: Path, default ROOT. A git work tree whose HEAD is being released.

    The notes name source_tag as the Custom-skills tag ais-max came from,
    then list the title of every commit reachable from HEAD and not from
    last_tag, one per line, newest first. With last_tag None they list every
    commit reachable from HEAD. A commit from last_tag or before never
    appears.

    Raises PublishError when git can't read repo's history, or last_tag
    isn't a tag in repo. The message carries git's.

    Reads only. Runs only local git and writes nothing.
    """
    raise NotImplementedError


def main(argv=None):
    """Publish one tree, or print the release notes, from the command line.

    argv: list[str] | None, default None, meaning sys.argv[1:]. One of:
        publish TREE REPO VERSION   as publish(Path(TREE), REPO, VERSION).
        notes LAST_TAG SOURCE_TAG   as release_notes(LAST_TAG or None,
                                    SOURCE_TAG, ROOT). LAST_TAG may be the
                                    empty string, as plan-release.py prints
                                    it on the first release.

    Returns the process exit code as an int, and never raises PublishError:
    - 0 after publish, having printed one line to stdout naming REPO, the
      tag, and whether it was published or skipped.
    - 0 after notes, having printed the notes, and nothing else, to stdout.
    - 1 when publish() or release_notes() raised PublishError, having
      printed "error: <message>" to stderr and nothing to stdout.
    - 2 when argv doesn't match either form, per argparse.
    """
    raise NotImplementedError


if __name__ == "__main__":
    sys.exit(main())
