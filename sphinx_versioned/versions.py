import logging
import os

os.environ["GIT_PYTHON_REFRESH"] = "quiet"

import pathlib
from contextlib import contextmanager
from dataclasses import dataclass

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


class _BranchTag:
    """Relative links to the index pages for a set of branches and tags."""

    def __init__(self, versions: list[Version], build_directory: str | pathlib.Path) -> None:
        self.build_directory = pathlib.Path(build_directory)
        self.build_directory.mkdir(parents=True, exist_ok=True)
        self.branches: dict[str, str] = {}
        self.tags: dict[str, str] = {}
        for version in versions:
            links = self.tags if isinstance(version, git.TagReference) else self.branches
            links[version.name] = f"../{version.name}/index.html"


class GitVersions(_BranchTag):
    """Handles git branches and tags.

    Parameters
    ----------
    git_root : str, Path or None
        Git repository root directory.
    build_directory : str or Path
        Path of build directory.
    force_branches : :class:`bool`
        This option allows `GitVersions` to treat the detached commits as normal branches.
        Use this option to build docs for detached head/commits.
    """

    def __init__(
        self,
        git_root: str | pathlib.Path | None,
        build_directory: str | pathlib.Path,
        force_branches: bool,
    ) -> None:
        self.git_root = git_root
        self.force_branches = force_branches
        self.repo = git.Repo(git_root)
        if self.repo.bare:
            self.repo = git.Repo(os.getcwd())
            if self.repo.bare:
                log.error("The git repository is bare. Add some commits then try again!")
                raise SystemExit(-1)
        log.info("latched into the git repo")

        self.all_versions: list[Version] = [*self.repo.tags, *self.repo.branches]
        super().__init__(self.all_versions, build_directory)

        # A forced detached commit is a build candidate alongside the repository refs.
        if self.repo.head.is_detached:
            log.warning("git head detached %s", self.repo.head.is_detached)
            if self.force_branches:
                log.debug("Forcing detached commit into PseudoBranch")
                self.all_versions.append(PseudoBranch(self.repo.head.object.hexsha))

        log.debug("Found versions: %s", [x.name for x in self.all_versions])

    def checkout(self, name, *args, **kwargs) -> bool:
        """git checkout the branch/tag with its ``name``.

        Parameters
        ----------
        name : :class:`str`
            Name of the branch/tag.
        """
        log.debug("git checkout branch/tag: `%s`", name)
        return self.repo.git.checkout(name, *args, **kwargs)

    @contextmanager
    def checked_out(self, name: str):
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


class BuiltVersions(_BranchTag):
    """Handles versions to build.

    Parameters
    ----------
    versions : :class:`list`
        Versions to build.
    build_directory : str or Path
        Path of the build directory.
    """
