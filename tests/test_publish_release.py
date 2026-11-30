"""Tests for scripts/publish-release.py, which publishes a built plugin tree
to a release repo and writes the release notes, and for the release repo
README drafts in docs/release-readmes/.

Every publish test runs against a local bare repo standing in for a release
repo, with real git. Notes tests run against a fake repo in a temp folder.
The command-line notes tests read this repo's own history.
"""

import contextlib
import importlib.util
import io
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "publish-release.py"
spec = importlib.util.spec_from_file_location("publish_release", SCRIPT)
publish_release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publish_release)

publish = publish_release.publish
release_notes = publish_release.release_notes
main = publish_release.main
PublishError = publish_release.PublishError

READMES = ROOT / "docs" / "release-readmes"
RELEASE_REPOS = ("skills-claude", "skills-codex", "skills-agy")
SOURCE_REPO_URL = "https://github.com/kthaisociety/skills"


def git(cwd, *args):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
         "-c", "tag.gpgsign=false", "-c", "init.defaultBranch=master", *args],
        cwd=cwd, check=True, capture_output=True, text=True,
    ).stdout.strip()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


class ReleaseRepoCase(unittest.TestCase):
    """A bare release repo on master holding the three kept paths and one stale
    plugin file, and a built tree ready to publish to it."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name)
        self.remote = self.base / "skills-claude.git"
        git(self.base, "init", "-q", "--bare", "-b", "master", str(self.remote))
        seed = self.base / "seed"
        seed.mkdir()
        git(seed, "init", "-q", "-b", "master")
        write(seed / "README.md", "hand-written readme\n")
        write(seed / "LICENSE", "license text\n")
        write(seed / ".github" / "workflows" / "keep.yml", "name: keep\n")
        write(seed / "ais" / "skills" / "old-skill" / "SKILL.md", "stale\n")
        git(seed, "add", "-A")
        git(seed, "commit", "-q", "-m", "Initial commit")
        git(seed, "push", "-q", str(self.remote), "master")
        self.seed = seed

        self.tree = self.base / "tree"
        write(self.tree / ".claude-plugin" / "marketplace.json", '{"name": "ais-claude"}\n')
        write(self.tree / "ais" / "skills" / "new-ticket" / "SKILL.md", "new ticket\n")
        write(self.tree / "ais-max" / "skills" / "tdd" / "SKILL.md", "tdd\n")

    @property
    def url(self):
        return str(self.remote)

    def files(self, ref="master"):
        out = git(self.remote, "ls-tree", "-r", "--name-only", ref)
        return set(out.splitlines()) if out else set()

    def show(self, path, ref="master"):
        return git(self.remote, "show", f"{ref}:{path}")

    def head(self, ref="master"):
        return git(self.remote, "rev-parse", ref)

    def tag_commit(self, tag):
        return git(self.remote, "rev-parse", f"refs/tags/{tag}^{{commit}}")

    def has_tag(self, tag):
        return bool(git(self.remote, "tag", "--list", tag))

    def reject_pushes(self):
        hook = self.remote / "hooks" / "pre-receive"
        hook.write_text(
            "#!/bin/sh\n"
            "# Reject any branch update, as a release repo whose branch moved\n"
            "# would. Tags alone are let through, so a tag pushed anyway shows.\n"
            "while read old new ref; do\n"
            "  case \"$ref\" in refs/heads/*) echo 'rejected by test hook' >&2; exit 1;; esac\n"
            "done\n"
        )
        hook.chmod(0o755)

    def tag_remote(self, tag):
        git(self.seed, "tag", tag)
        git(self.seed, "push", "-q", str(self.remote), tag)


# Publishing replaces the tree files and keeps the kept paths.

class TestPublishReplacesFiles(ReleaseRepoCase):

    def test_tree_files_land_on_the_branch(self):
        """Every file of the tree is on the default branch after a publish."""
        publish(self.tree, self.url, "1.0.0")
        self.assertIn("ais/skills/new-ticket/SKILL.md", self.files())

    def test_tree_file_content_is_byte_for_byte(self):
        """A published file holds exactly the tree's bytes."""
        publish(self.tree, self.url, "1.0.0")
        self.assertEqual(self.show("ais-max/skills/tdd/SKILL.md"), "tdd")

    def test_hidden_folders_in_the_tree_are_published(self):
        """A dot-folder in the tree, like .claude-plugin, is published too."""
        publish(self.tree, self.url, "1.0.0")
        self.assertIn(".claude-plugin/marketplace.json", self.files())

    def test_file_not_in_the_tree_is_removed(self):
        """A plugin file the tree no longer has is gone from the branch."""
        publish(self.tree, self.url, "1.0.0")
        self.assertNotIn("ais/skills/old-skill/SKILL.md", self.files())

    def test_readme_is_kept(self):
        """README.md stays as the release repo had it."""
        publish(self.tree, self.url, "1.0.0")
        self.assertEqual(self.show("README.md"), "hand-written readme")

    def test_license_is_kept(self):
        """LICENSE stays as the release repo had it."""
        publish(self.tree, self.url, "1.0.0")
        self.assertEqual(self.show("LICENSE"), "license text")

    def test_github_folder_is_kept(self):
        """Files under .github/ stay as the release repo had them."""
        publish(self.tree, self.url, "1.0.0")
        self.assertEqual(self.show(".github/workflows/keep.yml"), "name: keep")

    def test_branch_holds_nothing_but_tree_and_kept_paths(self):
        """The branch holds the tree's files plus the kept paths, and nothing else."""
        publish(self.tree, self.url, "1.0.0")
        self.assertEqual(self.files(), {
            ".claude-plugin/marketplace.json",
            "ais/skills/new-ticket/SKILL.md",
            "ais-max/skills/tdd/SKILL.md",
            "README.md",
            "LICENSE",
            ".github/workflows/keep.yml",
        })

    def test_missing_kept_path_stays_absent(self):
        """A kept path the branch didn't have isn't created."""
        git(self.seed, "rm", "-q", "README.md")
        git(self.seed, "commit", "-q", "-m", "Drop readme")
        git(self.seed, "push", "-q", str(self.remote), "master")
        publish(self.tree, self.url, "1.0.0")
        self.assertNotIn("README.md", self.files())

    def test_tree_is_left_unchanged(self):
        """Publishing reads the tree and never changes it."""
        before = sorted(p.relative_to(self.tree).as_posix() for p in self.tree.rglob("*"))
        publish(self.tree, self.url, "1.0.0")
        after = sorted(p.relative_to(self.tree).as_posix() for p in self.tree.rglob("*"))
        self.assertEqual(before, after)


# Publishing makes one commit, pushed without force, tagged, on the default branch.

class TestPublishCommitsAndTags(ReleaseRepoCase):

    def test_returns_published(self):
        """A publish to an untagged repo returns "published"."""
        self.assertEqual(publish(self.tree, self.url, "1.0.0"), "published")

    def test_commit_is_titled_with_the_release(self):
        """The new commit is titled "Release vX.Y.Z"."""
        publish(self.tree, self.url, "1.2.3")
        self.assertEqual(git(self.remote, "log", "-1", "--format=%s", "master"), "Release v1.2.3")

    def test_commit_is_authored_by_the_release_app(self):
        """The new commit names the release App's bot as author and committer."""
        publish(self.tree, self.url, "1.0.0")
        self.assertEqual(
            git(self.remote, "log", "-1", "--format=%an <%ae>%n%cn <%ce>", "master"),
            "kthais-skills-release[bot] <363180831+kthais-skills-release[bot]@users.noreply.github.com>\n"
            "kthais-skills-release[bot] <363180831+kthais-skills-release[bot]@users.noreply.github.com>",
        )

    def test_one_commit_is_added(self):
        """A publish adds exactly one commit on top of the branch."""
        before = self.head()
        publish(self.tree, self.url, "1.0.0")
        self.assertEqual(git(self.remote, "rev-list", "--count", f"{before}..master"), "1")

    def test_new_commit_sits_on_the_old_head(self):
        """The branch moves forward from its old commit, never replacing history."""
        before = self.head()
        publish(self.tree, self.url, "1.0.0")
        self.assertEqual(git(self.remote, "rev-parse", "master^"), before)

    def test_tag_points_at_the_pushed_commit(self):
        """The vX.Y.Z tag points at the commit the publish pushed."""
        publish(self.tree, self.url, "1.0.0")
        self.assertEqual(self.tag_commit("v1.0.0"), self.head())

    def test_default_branch_is_read_from_the_repo(self):
        """With HEAD on a branch other than master, the publish goes to that branch."""
        git(self.seed, "push", "-q", str(self.remote), "master:trunk")
        git(self.remote, "symbolic-ref", "HEAD", "refs/heads/trunk")
        publish(self.tree, self.url, "1.0.0")
        self.assertIn("ais/skills/new-ticket/SKILL.md", self.files("trunk"))

    def test_other_branches_are_untouched(self):
        """Only the default branch changes."""
        git(self.seed, "push", "-q", str(self.remote), "master:trunk")
        git(self.remote, "symbolic-ref", "HEAD", "refs/heads/trunk")
        before = self.head("master")
        publish(self.tree, self.url, "1.0.0")
        self.assertEqual(self.head("master"), before)

    def test_unchanged_branch_gets_no_new_commit(self):
        """When the branch already matches the tree, no commit is made."""
        publish(self.tree, self.url, "1.0.0")
        git(self.remote, "tag", "-d", "v1.0.0")
        before = self.head()
        publish(self.tree, self.url, "1.0.0")
        self.assertEqual(self.head(), before)

    def test_unchanged_branch_is_still_tagged(self):
        """When the branch already matches, the tag goes on its current commit."""
        publish(self.tree, self.url, "1.0.0")
        git(self.remote, "tag", "-d", "v1.0.0")
        publish(self.tree, self.url, "1.0.0")
        self.assertEqual(self.tag_commit("v1.0.0"), self.head())


# A repo that already has the tag is skipped.

class TestPublishSkipsTaggedRepo(ReleaseRepoCase):

    def test_returns_skipped(self):
        """A repo that already has the tag returns "skipped"."""
        self.tag_remote("v1.0.0")
        self.assertEqual(publish(self.tree, self.url, "1.0.0"), "skipped")

    def test_skipped_repo_branch_is_unchanged(self):
        """Skipping leaves the branch where it was."""
        self.tag_remote("v1.0.0")
        before = self.head()
        publish(self.tree, self.url, "1.0.0")
        self.assertEqual(self.head(), before)

    def test_skip_trusts_the_tag_wherever_it_points(self):
        """A tag that points at an older commit is still a skip, and isn't moved."""
        self.tag_remote("v1.0.0")
        tagged = self.tag_commit("v1.0.0")
        write(self.seed / "extra.txt", "later\n")
        git(self.seed, "add", "-A")
        git(self.seed, "commit", "-q", "-m", "Later")
        git(self.seed, "push", "-q", str(self.remote), "master")
        publish(self.tree, self.url, "1.0.0")
        self.assertEqual(self.tag_commit("v1.0.0"), tagged)

    def test_other_version_tag_does_not_skip(self):
        """Only the exact vX.Y.Z tag causes a skip."""
        self.tag_remote("v0.9.0")
        self.assertEqual(publish(self.tree, self.url, "1.0.0"), "published")


# A rejected push stops the publish, and no tag goes up.

class TestPublishRejectedPush(ReleaseRepoCase):

    def test_rejected_push_raises(self):
        """A release repo that rejects the push raises PublishError."""
        self.reject_pushes()
        with self.assertRaises(PublishError):
            publish(self.tree, self.url, "1.0.0")

    def test_rejected_push_message_names_the_repo(self):
        """The error for a rejected push names the release repo."""
        self.reject_pushes()
        with self.assertRaises(PublishError) as caught:
            publish(self.tree, self.url, "1.0.0")
        self.assertIn(self.url, str(caught.exception))

    def test_rejected_push_pushes_no_tag(self):
        """After a rejected push, the release repo has no tag."""
        self.reject_pushes()
        with contextlib.suppress(PublishError):
            publish(self.tree, self.url, "1.0.0")
        self.assertFalse(self.has_tag("v1.0.0"))


# Errors raised before anything is pushed.

class TestPublishErrors(ReleaseRepoCase):

    def assert_raises_and_pushes_nothing(self, tree, url, version):
        before = self.head()
        with self.assertRaises(PublishError):
            publish(tree, url, version)
        self.assertEqual(self.head(), before)

    def test_version_with_leading_v_is_rejected(self):
        """A version with a leading v raises PublishError and pushes nothing."""
        self.assert_raises_and_pushes_nothing(self.tree, self.url, "v1.0.0")

    def test_version_with_two_parts_is_rejected(self):
        """A version of two parts raises PublishError and pushes nothing."""
        self.assert_raises_and_pushes_nothing(self.tree, self.url, "1.0")

    def test_version_with_suffix_is_rejected(self):
        """A version with a suffix raises PublishError and pushes nothing."""
        self.assert_raises_and_pushes_nothing(self.tree, self.url, "1.0.0-rc1")

    def test_empty_version_is_rejected(self):
        """An empty version raises PublishError and pushes nothing."""
        self.assert_raises_and_pushes_nothing(self.tree, self.url, "")

    def test_missing_tree_is_rejected(self):
        """A tree path that doesn't exist raises PublishError and pushes nothing."""
        self.assert_raises_and_pushes_nothing(self.base / "nowhere", self.url, "1.0.0")

    def test_tree_that_is_a_file_is_rejected(self):
        """A tree path that is a file raises PublishError and pushes nothing."""
        path = self.base / "a-file"
        path.write_text("x")
        self.assert_raises_and_pushes_nothing(path, self.url, "1.0.0")

    def test_tree_holding_readme_is_rejected(self):
        """A tree with its own README.md raises PublishError and pushes nothing."""
        write(self.tree / "README.md", "built readme\n")
        self.assert_raises_and_pushes_nothing(self.tree, self.url, "1.0.0")

    def test_tree_holding_license_is_rejected(self):
        """A tree with its own LICENSE raises PublishError and pushes nothing."""
        write(self.tree / "LICENSE", "built license\n")
        self.assert_raises_and_pushes_nothing(self.tree, self.url, "1.0.0")

    def test_tree_holding_github_folder_is_rejected(self):
        """A tree with its own .github/ raises PublishError and pushes nothing."""
        write(self.tree / ".github" / "x.yml", "x\n")
        self.assert_raises_and_pushes_nothing(self.tree, self.url, "1.0.0")

    def test_tree_error_names_the_repo(self):
        """The error for a bad tree names the release repo."""
        with self.assertRaises(PublishError) as caught:
            publish(self.base / "nowhere", self.url, "1.0.0")
        self.assertIn(self.url, str(caught.exception))

    def test_unreachable_repo_is_rejected(self):
        """A repo git can't reach raises PublishError."""
        with self.assertRaises(PublishError):
            publish(self.tree, str(self.base / "no-such-repo.git"), "1.0.0")

    def test_unreachable_repo_error_names_it(self):
        """The error for an unreachable repo names it."""
        missing = str(self.base / "no-such-repo.git")
        with self.assertRaises(PublishError) as caught:
            publish(self.tree, missing, "1.0.0")
        self.assertIn(missing, str(caught.exception))

    def test_repo_with_no_commit_is_rejected(self):
        """A release repo with no commit has no default branch, and raises PublishError."""
        empty = self.base / "empty.git"
        git(self.base, "init", "-q", "--bare", "-b", "master", str(empty))
        with self.assertRaises(PublishError):
            publish(self.tree, str(empty), "1.0.0")

    def test_repo_with_no_commit_gets_no_tag(self):
        """A release repo with no commit is left with no tag."""
        empty = self.base / "empty.git"
        git(self.base, "init", "-q", "--bare", "-b", "master", str(empty))
        with contextlib.suppress(PublishError):
            publish(self.tree, str(empty), "1.0.0")
        self.assertEqual(git(empty, "tag", "--list"), "")


# Release notes.

class NotesCase(unittest.TestCase):
    """A fresh git repo on main whose first commit is titled "first: the start"."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = Path(self._tmp.name) / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        self.commit("first: the start")

    def commit(self, title):
        git(self.repo, "commit", "-q", "--allow-empty", "-m", title)

    def tag(self, name):
        git(self.repo, "tag", name)


class TestReleaseNotes(NotesCase):

    def test_names_the_custom_skills_tag(self):
        """The notes name the Custom-skills tag ais-max came from."""
        notes = release_notes(None, "v2.1.0", self.repo)
        self.assertIn("v2.1.0", notes)

    def test_lists_commits_after_last_tag(self):
        """A commit after the last release tag is listed by its title."""
        self.tag("v1.0.0")
        self.commit("feat: a new skill")
        self.assertIn("feat: a new skill", release_notes("v1.0.0", "v2.1.0", self.repo))

    def test_omits_commits_before_last_tag(self):
        """A commit at or before the last release tag isn't listed."""
        self.tag("v1.0.0")
        self.commit("feat: a new skill")
        self.assertNotIn("first: the start", release_notes("v1.0.0", "v2.1.0", self.repo))

    def test_lists_every_commit_after_last_tag(self):
        """Every commit since the last release tag is listed, not just the newest."""
        self.tag("v1.0.0")
        self.commit("fix: one")
        self.commit("fix: two")
        self.assertIn("fix: one", release_notes("v1.0.0", "v2.1.0", self.repo))

    def test_first_release_lists_the_first_commit(self):
        """With no last tag, the very first commit is listed."""
        self.commit("feat: later")
        self.assertIn("first: the start", release_notes(None, "v2.1.0", self.repo))

    def test_first_release_lists_the_newest_commit(self):
        """With no last tag, the newest commit is listed."""
        self.commit("feat: later")
        self.assertIn("feat: later", release_notes(None, "v2.1.0", self.repo))

    def test_newest_commit_comes_first(self):
        """Titles are listed newest first."""
        self.tag("v1.0.0")
        self.commit("fix: older")
        self.commit("fix: newer")
        notes = release_notes("v1.0.0", "v2.1.0", self.repo)
        self.assertLess(notes.index("fix: newer"), notes.index("fix: older"))

    def test_each_title_is_on_its_own_line(self):
        """Each commit title sits on a line of its own."""
        self.tag("v1.0.0")
        self.commit("fix: one")
        self.commit("fix: two")
        lines = release_notes("v1.0.0", "v2.1.0", self.repo).splitlines()
        self.assertFalse(any("fix: one" in line and "fix: two" in line for line in lines))

    def test_unknown_last_tag_raises(self):
        """A last tag the repo doesn't have raises PublishError."""
        with self.assertRaises(PublishError):
            release_notes("v9.9.9", "v2.1.0", self.repo)

    def test_non_git_folder_raises(self):
        """A folder that isn't a git work tree raises PublishError."""
        plain = Path(self._tmp.name) / "plain"
        plain.mkdir()
        with self.assertRaises(PublishError):
            release_notes(None, "v2.1.0", plain)


# The command line.

def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestMainPublish(ReleaseRepoCase):

    def test_publish_exits_0(self):
        """publish on a good tree and repo exits 0."""
        code, _, _ = run_main(["publish", str(self.tree), self.url, "1.0.0"])
        self.assertEqual(code, 0)

    def test_publish_actually_publishes(self):
        """publish from the command line tags the release repo."""
        run_main(["publish", str(self.tree), self.url, "1.0.0"])
        self.assertTrue(self.has_tag("v1.0.0"))

    def test_publish_prints_one_line(self):
        """publish prints exactly one line to stdout."""
        _, out, _ = run_main(["publish", str(self.tree), self.url, "1.0.0"])
        self.assertEqual(len(out.strip().splitlines()), 1)

    def test_publish_line_names_the_repo(self):
        """The publish line names the release repo."""
        _, out, _ = run_main(["publish", str(self.tree), self.url, "1.0.0"])
        self.assertIn(self.url, out)

    def test_publish_line_names_the_tag(self):
        """The publish line names the tag."""
        _, out, _ = run_main(["publish", str(self.tree), self.url, "1.0.0"])
        self.assertIn("v1.0.0", out)

    def test_publish_line_says_published(self):
        """The publish line says the tree was published."""
        _, out, _ = run_main(["publish", str(self.tree), self.url, "1.0.0"])
        self.assertIn("published", out)

    def test_skipped_line_says_skipped(self):
        """On a repo that has the tag, the line says skipped."""
        self.tag_remote("v1.0.0")
        _, out, _ = run_main(["publish", str(self.tree), self.url, "1.0.0"])
        self.assertIn("skipped", out)

    def test_skipped_exits_0(self):
        """A skip is a success, so it exits 0."""
        self.tag_remote("v1.0.0")
        code, _, _ = run_main(["publish", str(self.tree), self.url, "1.0.0"])
        self.assertEqual(code, 0)

    def test_publish_error_exits_1(self):
        """A PublishError exits 1."""
        self.reject_pushes()
        code, _, _ = run_main(["publish", str(self.tree), self.url, "1.0.0"])
        self.assertEqual(code, 1)

    def test_publish_error_goes_to_stderr(self):
        """A PublishError prints "error: <message>" to stderr."""
        self.reject_pushes()
        _, _, err = run_main(["publish", str(self.tree), self.url, "1.0.0"])
        self.assertTrue(err.startswith("error: "))

    def test_publish_error_prints_nothing_to_stdout(self):
        """A PublishError prints nothing to stdout."""
        self.reject_pushes()
        _, out, _ = run_main(["publish", str(self.tree), self.url, "1.0.0"])
        self.assertEqual(out, "")

    def test_publish_with_missing_argument_exits_2(self):
        """publish without a version exits 2."""
        with contextlib.redirect_stderr(io.StringIO()):
            code, _, _ = run_main(["publish", str(self.tree), self.url])
        self.assertEqual(code, 2)


class TestMainNotes(unittest.TestCase):

    def test_notes_with_empty_last_tag_exits_0(self):
        """notes with an empty LAST_TAG is the first release and exits 0."""
        code, _, _ = run_main(["notes", "", "v2.1.0"])
        self.assertEqual(code, 0)

    def test_notes_print_the_custom_skills_tag(self):
        """notes prints notes naming the Custom-skills tag."""
        _, out, _ = run_main(["notes", "", "v2.1.0"])
        self.assertIn("v2.1.0", out)

    def test_notes_with_unknown_tag_exits_1(self):
        """notes with a last tag the repo lacks exits 1."""
        code, _, _ = run_main(["notes", "v999.0.0", "v2.1.0"])
        self.assertEqual(code, 1)

    def test_notes_error_goes_to_stderr(self):
        """A notes error prints "error: <message>" to stderr."""
        _, _, err = run_main(["notes", "v999.0.0", "v2.1.0"])
        self.assertTrue(err.startswith("error: "))

    def test_no_subcommand_exits_2(self):
        """No arguments at all exits 2."""
        with contextlib.redirect_stderr(io.StringIO()):
            code, _, _ = run_main([])
        self.assertEqual(code, 2)

    def test_unknown_subcommand_exits_2(self):
        """An unknown subcommand exits 2."""
        with contextlib.redirect_stderr(io.StringIO()):
            code, _, _ = run_main(["release"])
        self.assertEqual(code, 2)


# One hand-written README draft per release repo.

class TestReleaseReadmes(unittest.TestCase):

    def read(self, repo):
        return (READMES / f"{repo}.md").read_text(encoding="utf-8")

    def test_each_release_repo_has_a_draft(self):
        """docs/release-readmes/ holds a draft for each release repo."""
        for repo in RELEASE_REPOS:
            with self.subTest(repo=repo):
                self.assertTrue((READMES / f"{repo}.md").is_file())

    def test_each_draft_links_back_to_this_repo(self):
        """Each draft links back to kthaisociety/skills for what the skills are."""
        for repo in RELEASE_REPOS:
            with self.subTest(repo=repo):
                self.assertIn(SOURCE_REPO_URL, self.read(repo))

    def test_each_draft_names_its_own_release_repo(self):
        """Each draft names the release repo it installs from."""
        for repo in RELEASE_REPOS:
            with self.subTest(repo=repo):
                self.assertIn(f"kthaisociety/{repo}", self.read(repo))

    def test_no_draft_names_another_release_repo(self):
        """A draft covers only its own agent, so it names no other release repo."""
        for repo in RELEASE_REPOS:
            for other in RELEASE_REPOS:
                if other != repo:
                    with self.subTest(repo=repo, other=other):
                        self.assertNotIn(f"kthaisociety/{other}", self.read(repo))

    def test_each_draft_installs_ais_max(self):
        """Each draft covers installing ais-max."""
        for repo in RELEASE_REPOS:
            with self.subTest(repo=repo):
                self.assertIn("ais-max", self.read(repo))

    def test_each_draft_covers_updating(self):
        """Each draft has update steps."""
        for repo in RELEASE_REPOS:
            with self.subTest(repo=repo):
                self.assertIn("update", self.read(repo).lower())


if __name__ == "__main__":
    unittest.main()
