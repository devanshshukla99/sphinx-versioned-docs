import logging
import os

os.environ["GIT_PYTHON_REFRESH"] = "quiet"

from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal
from urllib.parse import quote

import git

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Version:
    """A public version name and the Git ref or expression it represents.

    Parameters
    ----------
    name : :class:`str`
        Name of the version in the selector and output directory.
    ref : :class:`str`
        Full Git ref or revision expression.
    kind : :class:`str`
        One of ``branch``, ``tag`` or ``revision``.
    sha : :class:`str` or None
        Commit hash, or ``None`` until the revision is pinned.
    """

    name: str
    ref: str
    kind: Literal["branch", "tag", "revision"]
    sha: str | None = None


def version_index_url(name: str) -> str:
    """Encode the Git ref as a URL path, preserving nested directories."""
    return quote((Path(name) / "index.html").as_posix(), safe="/")


class BuiltVersions:
    """Handles versions to build.

    Group relative navigation links by tag and branch, including detached commits as branches.

    Parameters
    ----------
    versions : :class:`list`
        Versions to be built.
    current_version : :class:`str`
        Name of the version being built, used to calculate relative links.
    """

    def __init__(self, versions: list[Version], current_version: str = "") -> None:
        self.branches: dict[str, str] = {}
        self.tags: dict[str, str] = {}
        output_root = "../" * max(1, len(Path(current_version).parts))
        for version in versions:
            links = self.tags if version.kind == "tag" else self.branches
            links[version.name] = output_root + version_index_url(version.name)


class GitVersions:
    """Discover Git references and manage checkouts.

    Parameters
    ----------
    git_root : str, Path or None
        Git repository root directory.
    force_branches : :class:`bool`
        This option allows `GitVersions` to treat the detached commits as normal branches.
        Use this option to build docs for detached head/commits.
    """

    def __init__(self, git_root: str | Path | None, force_branches: bool) -> None:
        self.git_root = git_root
        self.force_branches = force_branches

        self.repo = git.Repo(git_root)
        if self.repo.bare:
            self.repo = git.Repo(os.getcwd())
            if self.repo.bare:
                msg = "The git repository is bare. Add some commits then try again!"
                raise ValueError(msg)

        self.all_versions = [
            *(Version(tag.name, tag.path, "tag") for tag in self.repo.tags),
            *(Version(branch.name, branch.path, "branch") for branch in self.repo.branches),
        ]

        if self.repo.head.is_detached and force_branches:
            self.all_versions.append(self.active_branch)

        log.debug("Found versions: %s", [x.name for x in self.all_versions])

    def _find_remote_branch(self, name: str) -> git.RemoteReference | None:
        """Match a short branch name against fetched refs of configured remotes."""
        matches = {
            remote.name: ref
            for remote in self.repo.remotes
            for ref in remote.refs
            if ref.path == f"refs/remotes/{remote.name}/{name}"
        }

        if len(matches) <= 1:
            return next(iter(matches.values()), None)

        with self.repo.config_reader() as config:
            default_remote = config.get_value("checkout", "defaultRemote", "")

        if default_remote in matches:
            return matches[default_remote]

        candidates = ", ".join(ref.name for ref in matches.values())
        raise ValueError(f"Ambiguous remote branch {name!r}: {candidates}")

    def _resolve_revision(self, version: Version) -> Version:
        ref = version.ref
        if version.kind == "revision":
            # Keep Git expressions intact. Appending ^{commit} would change :/message.
            try:
                ref = self.repo.git.rev_parse("--verify", "--end-of-options", ref)
            except git.GitCommandError:
                remote = self._find_remote_branch(ref)
                if remote is None:
                    raise

                ref = remote.path
                version = replace(version, ref=ref, kind="branch")

        # Peel annotated tags and verify that the exact ref leads to a commit.
        sha = self.repo.git.rev_parse("--verify", "--end-of-options", f"{ref}^{{commit}}")
        return replace(version, sha=sha)

    def pin_revisions(self, versions: list[Version]) -> list[Version]:
        """Pin branches and tags by full ref and resolve forced expressions before HEAD changes."""
        pinned: list[Version] = []
        for version in versions:
            try:
                pinned.append(self._resolve_revision(version))
            except (git.GitCommandError, ValueError) as error:
                log.error("Cannot resolve %s to a commit: %s", version.name, error)
                raise SystemExit(1)

        return pinned

    def checkout(self, name: str, *, detach: bool = False) -> None:
        """Check out the branch or commit specified by ``name``.

        Parameters
        ----------
        name : :class:`str`
            Name of the local branch or commit hash to check out.
        detach : :class:`bool`
            Detach HEAD at the commit hash in ``name``.
        """
        if name.startswith("-") or name == "@":
            log.error("Invalid revision: %s", name)
            raise SystemExit(1)

        log.debug("Checking out: `%s`", name)
        try:
            # Never recreate a deleted local branch from a remote-tracking ref.
            revision = ("--detach", f"{name}^{{commit}}") if detach else ("--no-guess", name)
            # Protect ignored output and prevent Git from interpreting revisions as paths.
            self.repo.git.checkout("--no-overwrite-ignore", *revision, "--")
        except git.GitCommandError as error:
            log.error("Cannot check out %s: %s", name, error.stderr)
            raise SystemExit(1)

    @contextmanager
    def checked_out(self, version: Version) -> Generator[None]:
        """Restore the original branch or detached commit even if the build fails."""
        original = self.active_branch
        if original.name.startswith("-") or original.name == "@":
            log.error("Cannot safely restore the current branch: %s", original.name)
            raise SystemExit(1)

        if version.sha is None:
            raise ValueError(f"Unresolved version: {version.name}")

        local = version.kind == "branch" and version.ref.startswith("refs/heads/")
        try:
            if not local:
                self.checkout(version.sha, detach=True)
            elif version.ref != original.ref:
                self.checkout(version.ref.removeprefix("refs/heads/"))
                if self.active_branch.ref != version.ref:
                    log.error("Expected local branch %s after checkout", version.ref)
                    raise SystemExit(1)

            actual = self.repo.head.commit.hexsha
            if actual != version.sha:
                log.error("Expected %s at %s, but HEAD is at %s", version.name, version.sha, actual)
                raise SystemExit(1)
            yield
        finally:
            # A failing post-checkout hook can report an error after HEAD has changed.
            if self.active_branch.ref != original.ref:
                self.checkout(original.name, detach=original.kind == "revision")

    @property
    def active_branch(self) -> Version:
        """Property to get the currently active branch.

        For a detached HEAD, return a :class:`Version` with the commit hash.
        """
        if self.repo.head.is_detached:
            sha = self.repo.head.commit.hexsha
            return Version(sha, sha, "revision")

        branch = self.repo.active_branch
        return Version(branch.name, branch.path, "branch")
