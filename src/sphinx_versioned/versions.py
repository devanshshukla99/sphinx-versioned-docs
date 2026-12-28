import logging
import os

os.environ["GIT_PYTHON_REFRESH"] = "quiet"

from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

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


class BuiltVersions:
    """Group relative navigation links by tag and branch, including detached commits as branches."""

    def __init__(self, versions: list[Version], current_version: str = "") -> None:
        self.branches: dict[str, str] = {}
        self.tags: dict[str, str] = {}
        output_root = "../" * (current_version.count("/") + 1)
        for version in versions:
            links = self.tags if isinstance(version, git.TagReference) else self.branches
            links[version.name] = f"{output_root}{version.name}/index.html"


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

    def __init__(
        self,
        git_root: str | Path | None,
        force_branches: bool,
    ) -> None:
        self.git_root = git_root
        self.force_branches = force_branches

        self.repo = git.Repo(git_root)
        if self.repo.bare:
            self.repo = git.Repo(os.getcwd())
            if self.repo.bare:
                msg = "The git repository is bare. Add some commits then try again!"
                raise ValueError(msg)

        log.info("latched into the git repo")

        self.all_versions: list[Version] = [*self.repo.tags, *self.repo.branches]

        # A forced detached commit is a build candidate alongside the repository refs.
        if self.repo.head.is_detached and force_branches:
            self.all_versions.append(PseudoBranch(self.repo.head.commit.hexsha))

        log.debug("Found versions: %s", [x.name for x in self.all_versions])

    def checkout(self, name: str, *args: object, **kwargs: object) -> object:
        """git checkout the branch/tag with its ``name``.

        Parameters
        ----------
        name : :class:`str`
            Name of the branch/tag.
        """
        log.debug("Checking out: `%s`", name)
        return self.repo.git.checkout(name, *args, **kwargs)

    @contextmanager
    def checked_out(self, name: str) -> Generator[None]:
        """Restore the original branch or detached commit even if the build fails."""
        original = self.active_branch.name
        self.checkout(name)

        try:
            yield

        finally:
            self.checkout(original)

    @property
    def active_branch(self) -> Version:
        """Property to get the currently active branch."""

        if self.repo.head.is_detached:
            log.warning("git head detached: %s", self.repo.head.is_detached)
            return PseudoBranch(self.repo.head.object.hexsha)

        return self.repo.active_branch
