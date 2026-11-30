#!/usr/bin/env python3
"""Publish one built plugin tree to one release repo, or write the release notes. No extra packages.

The release workflow .github/workflows/release.yml calls this once per
release repo, then once for the notes. The workflow decides the order and
whether the run goes on (ADR-0012).

Usage:
    python3 scripts/publish-release.py publish TREE REPO VERSION
    python3 scripts/publish-release.py notes LAST_TAG SOURCE_TAG
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).absolute().parent.parent

KEPT = ("README.md", "LICENSE", ".github")
"""The paths at a release repo's root that a publish never changes. A
maintainer writes them by hand in the release repo."""

_VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
"""A release version, "X.Y.Z" with no leading zeros and no leading v."""

_BOT_IDENTITY = [
    "-c", "user.name=kthais-skills-release[bot]",
    "-c", "user.email=363180831+kthais-skills-release[bot]@users.noreply.github.com",
    "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false",
]
"""git options that commit and tag, unsigned, as the bot of the GitHub App
whose token pushes the release (ADR-0014). 363180831 is that bot's user ID,
not the App ID, so GitHub links each commit to the bot's profile."""


class PublishError(Exception):
    """A publish stopped before it finished. The message names the release
    repo and says why, in one line a maintainer can act on."""


def _git(repo, args, cwd=None):
    """Run git, return stdout, and raise PublishError naming repo on failure."""
    cmd = ["git", *_BOT_IDENTITY, *args]
    try:
        done = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                              env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    except OSError as err:
        raise PublishError(f"{repo}: {err}")
    if done.returncode != 0:
        raise PublishError(f"{repo}: git {args[0]} failed: {done.stderr.strip()}")
    return done.stdout


def _default_branch(repo):
    """The name of repo's default branch, read from where its HEAD points.

    Raises PublishError naming repo when repo has no commit on one.
    """
    listing = _git(repo, ["ls-remote", "--symref", repo, "HEAD"])
    for line in listing.splitlines():
        symref = re.match(r"ref: refs/heads/(\S+)\tHEAD$", line)
        if symref:
            return symref.group(1)
    raise PublishError(f"{repo}: no commit on a default branch")


def _replace_files(work, tree):
    """Make work's files those of tree, keeping .git and each KEPT path."""
    for child in work.iterdir():
        if child.name == ".git" or child.name in KEPT:
            continue
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child)
        else:
            child.unlink()
    for child in tree.iterdir():
        dest = work / child.name
        if child.is_dir() and not child.is_symlink():
            shutil.copytree(child, dest, symlinks=True)
        else:
            shutil.copy2(child, dest, follow_symlinks=False)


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
    if not isinstance(version, str) or not _VERSION.fullmatch(version):
        raise PublishError(f"{repo}: version {version!r} isn't X.Y.Z")
    tree = Path(tree)
    if not tree.is_dir():
        raise PublishError(f"{repo}: tree {tree} isn't a folder")
    for name in KEPT:
        if (tree / name).exists() or (tree / name).is_symlink():
            raise PublishError(f"{repo}: tree {tree} holds {name}, which a publish never changes")
    tag = f"v{version}"

    branch = _default_branch(repo)
    if _git(repo, ["ls-remote", "--tags", repo, f"refs/tags/{tag}"]).strip():
        return "skipped"

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        _git(repo, ["clone", "--quiet", "--branch", branch, "--single-branch", repo, str(work)])
        _replace_files(work, tree)
        _git(repo, ["add", "-A"], cwd=work)
        if _git(repo, ["status", "--porcelain"], cwd=work).strip():
            _git(repo, ["commit", "--quiet", "-m", f"Release {tag}"], cwd=work)
        _git(repo, ["push", "--quiet", "origin", f"HEAD:refs/heads/{branch}"], cwd=work)
        _git(repo, ["tag", tag], cwd=work)
        _git(repo, ["push", "--quiet", "origin", f"refs/tags/{tag}"], cwd=work)
    return "published"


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
    def run(*args):
        try:
            done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
        except OSError as err:
            raise PublishError(str(err))
        if done.returncode != 0:
            raise PublishError(done.stderr.strip() or f"git {args[0]} failed")
        return done.stdout

    span = "HEAD"
    if last_tag:
        run("rev-parse", "--verify", "--quiet", f"refs/tags/{last_tag}^{{commit}}")
        span = f"refs/tags/{last_tag}..HEAD"
    titles = run("log", "--format=%s", span).splitlines()
    lines = [f"ais-max came from Custom-skills {source_tag}.", "", "## Changes", ""]
    lines += [f"- {t}" for t in titles]
    return "\n".join(lines) + "\n"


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
    parser = argparse.ArgumentParser(prog="publish-release.py")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("publish")
    p.add_argument("tree")
    p.add_argument("repo")
    p.add_argument("version")
    n = sub.add_parser("notes")
    n.add_argument("last_tag")
    n.add_argument("source_tag")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exit_:
        return exit_.code if isinstance(exit_.code, int) else 1
    try:
        if args.command == "publish":
            result = publish(Path(args.tree), args.repo, args.version)
            out = f"{args.repo}: v{args.version} {result}"
        else:
            out = release_notes(args.last_tag or None, args.source_tag, ROOT).rstrip("\n")
    except PublishError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
