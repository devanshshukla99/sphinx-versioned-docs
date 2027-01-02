import logging
import os

os.environ["GIT_PYTHON_REFRESH"] = "quiet"

from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote

import git

log = logging.getLogger(__name__)


@dataclass(repr=False, eq=False)
class PseudoBranch:
    """Class to generate a branch/pseudo-branch for git detached head/commit.

    Parameters
    ----------
    name : :class:`str`
        Branch/pseudo-branch name.
    """

    name: str

    def __repr__(self) -> str:
        return self.name


Version = git.Reference | PseudoBranch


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
            links = self.tags if isinstance(version, git.TagReference) else self.branches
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

        self.all_versions: list[Version] = [*self.repo.tags, *self.repo.branches]
        self._pinned_revisions: dict[str, str] = {}

        if self.repo.head.is_detached and force_branches:
            self.all_versions.append(self.active_branch)

        log.debug("Found versions: %s", [x.name for x in self.all_versions])

    def pin_revisions(self, versions: list[Version], *, include_branches: bool = False) -> None:
        """Resolve revisions once, leaving branches attached for in-place checkouts."""
        for version in versions:
            if isinstance(version, git.Head) and not include_branches:
                continue

            try:
                if isinstance(version, PseudoBranch):
                    # Appending ^{commit} would change the search pattern for :/message.
                    oid = self.repo.git.rev_parse("--verify", "--end-of-options", version.name)
                    commit = self.repo.commit(oid)
                else:
                    commit = version.commit
                self._pinned_revisions[version.name] = commit.hexsha
            except (git.GitCommandError, ValueError) as error:
                log.error("Cannot resolve %s to a commit: %s", version.name, error)
                raise SystemExit(1)

    @contextmanager
    def worktree(self, name: str) -> Generator[Path]:
        """Build from a pinned commit without switching the caller's HEAD."""
        with TemporaryDirectory(suffix="sphinx_versioned") as directory:
            root = Path(directory) / "source"
            try:
                try:
                    commit = self._pinned_revisions[name]
                    self.repo.git.worktree("add", "--detach", str(root), f"{commit}^{{commit}}")

                except git.GitCommandError as error:
                    log.error("Cannot create worktree for %s at %s: %s", name, root, error.stderr)
                    raise SystemExit(1) from error

                yield root

            finally:
                # A failed post-checkout hook can leave a registered worktree.
                if (root / ".git").exists():
                    try:
                        self.repo.git.worktree("remove", "--force", str(root))

                    except git.GitCommandError as error:
                        log.error("Cannot remove worktree at %s: %s", root, error.stderr)
                        raise SystemExit(1) from error

    def checkout(self, name: str, *, detach: bool = False) -> None:
        """Check out the branch/tag by its ``name``.

        Parameters
        ----------
        name : :class:`str`
            Name of the branch/tag or commit to check out.
        detach : :class:`bool`
            Restore a detached HEAD using the commit hash in ``name``.
        """
        oid = name if detach else self._pinned_revisions.get(name)

        # Git interprets a bare `@` as `HEAD` even when `refs/heads/@` exists
        if name.startswith("-") or (name == "@" and not oid):
            log.error("Invalid revision: %s", name)
            raise SystemExit(1)

        log.debug("Checking out: `%s`", name)
        try:
            # Older revisions may track files that are now ignored, including published docs.
            revision = ("--detach", f"{oid}^{{commit}}") if oid else (name,)
            # A trailing -- prevents Git from treating a missing revision as a tracked path.
            self.repo.git.checkout("--no-overwrite-ignore", *revision, "--")
        except git.GitCommandError as error:
            log.error("Cannot check out %s: %s", name, error.stderr)
            raise SystemExit(1)

    @contextmanager
    def checked_out(self, name: str) -> Generator[None]:
        """Restore the original branch or detached commit even if the build fails."""
        original = self.active_branch

        if original.name.startswith("-") or original.name == "@":
            log.error("Cannot safely restore the current branch: %s", original.name)
            raise SystemExit(1)

        detached = isinstance(original, PseudoBranch)
        try:
            # A failing post-checkout hook can report an error after HEAD has changed.
            self.checkout(name)
            yield
        finally:
            if self.repo.head.is_detached != detached or self.active_branch.name != original.name:
                self.checkout(original.name, detach=detached)

    @property
    def active_branch(self) -> Version:
        """Property to get the currently active branch.

        For a detached HEAD, return a :class:`PseudoBranch` with the commit hash.
        """
        if self.repo.head.is_detached:
            return PseudoBranch(self.repo.head.commit.hexsha)
        return self.repo.active_branch
