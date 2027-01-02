import fnmatch
import logging
import os
import shutil
from collections.abc import Generator
from contextlib import chdir, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
from typing import Never, NotRequired, TypedDict

from rich import print as rich_print
from rich.text import Text
from sphinx.cmd.build import build_main
from sphinx.errors import SphinxError

from sphinx_versioned.lib import sphinx_environment
from sphinx_versioned.sphinx_ import EventHandlers, prepare_assets
from sphinx_versioned.versions import BuiltVersions, GitVersions, PseudoBranch, Version, version_index_url

log = logging.getLogger(__name__)


def _fail(message: str) -> Never:
    log.error(message)
    raise SystemExit(1)


class BuildPathError(ValueError):
    def __init__(self, option: str, message: str) -> None:
        self.option = option
        super().__init__(message)


class BuildConfig(TypedDict):
    """Options accepted by :class:`~sphinx_versioned.build.VersionedDocs`."""

    git_root: str | Path | None
    output_dir: str | Path
    local_conf: str | Path
    force_branches: bool
    quiet: bool
    verbose: bool
    chdir: NotRequired[str | Path | None]
    main_branch: NotRequired[str | None]
    select_branches: NotRequired[list[str] | None]
    exclude_branches: NotRequired[list[str] | None]
    use_worktree: NotRequired[bool]
    prebuild_branches: NotRequired[bool]
    reset_intersphinx_mapping: NotRequired[bool]
    sphinx_compatibility: NotRequired[bool]
    floating_badge: NotRequired[bool]


def select_versions(
    versions: list[Version],
    include: list[str] | None = None,
    exclude: list[str] | None = None,
    force: bool = False,
) -> list[Version]:
    """Select unique versions matching the supplied patterns."""

    available: dict[str, Version] = {}
    collisions: set[str] = set()
    for version in versions:
        if version.name in available:
            collisions.add(version.name)

        available[version.name] = version

    selected = {} if include else available.copy()
    for pattern in include or ():
        matches = fnmatch.filter(available, pattern)
        if matches:
            selected.update((name, available[name]) for name in matches)
        elif force:
            log.warning("Forcing build for branch `%s`", pattern)
            selected[pattern] = PseudoBranch(pattern)
        else:
            log.error("Branch not found: `%s`; use --force to force the build", pattern)

    for pattern in exclude or ():
        for name in fnmatch.filter(selected, pattern):
            del selected[name]

    if conflicts := collisions & selected.keys():
        refs = ", ".join(f"refs/heads/{name} and refs/tags/{name}" for name in sorted(conflicts))
        _fail(f"Conflicting output directories for {refs}. Exclude or rename the conflicting refs.")

    return list(selected.values())


class VersionedDocs:
    """Handles main build workflow.

    The constructor first reads the config (input parameters via a :class:`dict`)
    and then handles various paths, like the current working directory,
    source directory and output directory.
    Further, it selects the branches to pre-build/build then finally generates the
    top-level ``index.html`` file.

    Parameters
    ----------
    config : :class:`dict`
        Build options described by :class:`~sphinx_versioned.build.BuildConfig`.
    debug : :class:`bool`
        Stop after branch selection when ``True``.
    """

    def __init__(self, config: BuildConfig, debug: bool = False) -> None:
        if config.get("reset_intersphinx_mapping") and config.get("prebuild_branches", True):
            log.warning("Disabling prebuild because intersphinx mappings are reset.")

            config = config.copy()
            config["prebuild_branches"] = False

        self.config = config
        self._handle_paths()

        self._versions_to_pre_build = select_versions(
            self.versions.all_versions,
            config.get("select_branches"),
            config.get("exclude_branches"),
            self.force_branches,
        )
        self._versions_to_build: list[Version] = []
        log.info("selected branches: %s", [x.name for x in self._versions_to_pre_build])

        self.main_branch = config.get("main_branch") or (
            self.versions.active_branch.name if self.force_branches else "main"
        )

        if debug:
            return

        self.prebuild()
        self.build()
        self._generate_top_level_index()

        names = ", ".join(version.name for version in self._built_version)
        rich_print(Text(f"Successfully built {names}", style="bright_green"))

    @property
    def prebuild_branches(self) -> bool:
        return self.config.get("prebuild_branches", True)

    @property
    def force_branches(self) -> bool:
        return self.config["force_branches"]

    @property
    def _additional_args(self) -> tuple[str, ...]:
        if self.config["verbose"]:
            return ("-vv",)

        return ("-Q",) if self.config["quiet"] else ()

    def _handle_paths(self) -> None:
        """Method to handle cwd and path for local config, as well as configure
        :class:`~sphinx_versioned.versions.GitVersions` and the output directory.
        """
        directory = self.config.get("chdir")
        self.chdir = Path(directory).absolute() if directory else Path.cwd()
        git_root = self.chdir / (self.config["git_root"] or ".")
        self.output_dir = self.chdir / self.config["output_dir"]

        self._check_output_symlinks(self.output_dir)

        if not git_root.is_dir():
            raise BuildPathError("--git-root", f"{git_root} is not a directory.")

        if self.output_dir.exists() and not self.output_dir.is_dir():
            raise BuildPathError("--output", f"{self.output_dir} is not a directory.")

        self.local_conf = self.chdir / self.config["local_conf"]
        if self.local_conf.name != "conf.py":
            self.local_conf /= "conf.py"

        if not self.local_conf.is_file():
            raise BuildPathError("--local-conf", f"Missing configuration file at {self.local_conf}")

        with chdir(self.chdir):
            self.versions = GitVersions(git_root, self.force_branches)

        self._ensure_output_dir(self.output_dir)
        self._output_root = self.output_dir.resolve()

    @staticmethod
    def _ensure_output_dir(path: Path) -> None:
        try:
            path.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise BuildPathError("--output", f"Cannot create output directory {path}: {exc}") from exc

    @staticmethod
    def _check_output_symlinks(path: Path) -> None:
        if path.is_symlink() or any(parent.is_symlink() for parent in path.parents):
            _fail(f"Symlink in output path: {path}")

    def _validate_destination(self, relative: Path) -> Path:
        """Check the original output root and every component of the destination."""
        root = self._output_root
        if self.output_dir.resolve() != root:
            _fail(f"Output directory changed during the build: {self.output_dir}")

        target = root / relative
        if relative.is_absolute() or ".." in relative.parts or root not in target.resolve().parents:
            _fail(f"Invalid version directory: {relative}")

        self._check_output_symlinks(self.output_dir / relative)

        if target.is_file() and target.stat().st_nlink > 1:
            _fail(f"Hard link in output path: {target}")

        return target

    def _validate_version_path(self, version: Path) -> Path:
        """Reject symlinks and nested builds inside an existing build before merging into it."""
        target = self._validate_destination(version)
        for entry in target.rglob("*"):
            if entry.is_symlink():
                _fail(f"Symlink inside version directory: {entry}")

            if entry.is_file() and entry.stat().st_nlink > 1:
                _fail(f"Hard link inside version directory: {entry}")

            if entry.name == ".buildinfo" and entry.parent != target:
                _fail(f"Version directory {target} contains existing version {entry.parent}.")

        return target

    def _validate_output_paths(self) -> None:
        """Check all destinations before copying the first version."""
        versions: set[Path] = set()
        for version in self._versions_to_build:
            path = Path(version.name)
            if path in versions:
                _fail(f"Multiple versions share the same output directory: {path}")

            self._validate_version_path(path)
            versions.add(path)

        parents = {parent for version in versions for parent in version.parents} - {Path(".")}
        if overlap := versions & parents:
            _fail(f"Version directory {min(overlap)} contains another selected version.")

        directories = versions | parents
        for directory in directories:
            path = self._output_root / directory
            if path.exists() and not path.is_dir():
                _fail(f"Cannot create a version directory because {path} is a file.")

            if directory in parents and (path / ".buildinfo").is_file():
                _fail(f"Existing version directory {path} would contain another version.")

        generate_redirect = self.main_branch in [version.name for version in self._versions_to_build]
        if generate_redirect:
            redirect = self._validate_destination(Path("index.html"))

            if Path("index.html") in directories or redirect.is_dir():
                _fail(f"The top-level redirect conflicts with a version directory at {redirect}.")

        # Restoring HEAD can remove the output directory if a prebuilt ref tracked it.
        self._ensure_output_dir(self._output_root)

        # Let the output filesystem resolve case and Unicode aliases;
        # Creating children first reserves their parents against later version names.
        with TemporaryDirectory(dir=self._output_root) as probe:
            if generate_redirect:
                (Path(probe) / "index.html").touch()

            for version_path in sorted(versions, key=lambda path: len(path.parts), reverse=True):
                try:
                    (Path(probe) / version_path).mkdir(parents=True)
                except (FileExistsError, NotADirectoryError):
                    _fail(f"Conflicting output path: {version_path}")

    def _generate_top_level_index(self) -> None:
        """Generate a top-level ``index.html`` which redirects to the main-branch version specified
        via ``main_branch``.
        """
        if not any(version.name == self.main_branch for version in self._built_version):
            log.critical("Skipping top-level index.html because %s was not built.", self.main_branch)
            return

        redirect = self._validate_destination(Path("index.html"))
        url = version_index_url(self.main_branch)
        redirect.write_text(
            f'<!DOCTYPE html>\n<meta http-equiv="refresh" content="0; url = {url}">\n',
            encoding="utf-8",
        )

    @contextmanager
    def _source_paths(self, name: str) -> Generator[tuple[Path, Path]]:
        """Provide the working directory and Sphinx source for this revision."""
        root = Path(self.versions.repo.working_dir)
        if not self.config.get("use_worktree", True):
            # A checkout can remove --chdir, so switch revisions from the repository root.
            with chdir(root), self.versions.checked_out(name):
                yield self.chdir, self.local_conf.parent

            return

        with self.versions.worktree(name) as source:

            def remap(path: Path) -> Path:
                absolute = Path(os.path.abspath(path))
                if absolute.is_relative_to(root):
                    return source / absolute.relative_to(root)

                return path

            yield remap(self.chdir), remap(self.local_conf.parent)

    def _build(self, name: str, target: str, handlers: EventHandlers | None = None) -> None:
        """Internal build method which carries out the pre-build or build
        inside a temporary directory.

        Parameters
        ----------
        name : :class:`str`
            Name of the branch, tag or commit to build.
        target : :class:`str`
            Temporary output directory.
        handlers : :class:`~sphinx_versioned.sphinx_.EventHandlers` or None
            Sphinx event handlers for the version selector. Omit for a pre-build.
        """
        with self._source_paths(name) as (working_dir, docs_dir):
            if not working_dir.is_dir():
                log.error("Working directory missing in %s: %s", name, working_dir)
                raise SphinxError

            with (
                chdir(working_dir),
                sphinx_environment(handlers, self.config.get("sphinx_compatibility", False)),
            ):
                if build_main((str(docs_dir), target, *self._additional_args)) != 0:
                    raise SphinxError

                if handlers is not None:
                    # Check for tracked symlinks before the original checkout removes them.
                    self._validate_version_path(Path(name))

    def prebuild(self) -> None:
        """Pre-build workflow.

        Method to pre-build the selected branches and tags in a temporary environment.
        When enabled, it builds each version with vanilla ``sphinx-build`` and passes
        on the versions that build successfully.

        The method carries out the transaction via the internal build method
        :meth:`~sphinx_versioned.build.VersionedDocs._build`.
        """
        self.versions.pin_revisions(
            self._versions_to_pre_build, include_branches=self.config.get("use_worktree", True)
        )
        if not self.prebuild_branches:
            self._versions_to_build = self._versions_to_pre_build
            return

        self._versions_to_build = []
        for version in self._versions_to_pre_build:
            log.info("Pre-building %s", version.name)
            try:
                with TemporaryDirectory(suffix="sphinx_versioned") as target:
                    self._build(version.name, target)
            except SphinxError:
                log.critical("Pre-build failed for %s", version.name)
            else:
                self._versions_to_build.append(version)

    def build(self) -> None:
        """Build workflow.

        Method to build each version in a temporary directory with
        :class:`sphinx_versioned.lib.ConfigInject` and inject the versions flyout menu
        into the footer or the sidebars.

        The method carries out the transaction via the internal build method
        :meth:`~sphinx_versioned.build.VersionedDocs._build`.
        Defer copying until all checkouts finish, since older revisions may track output files.
        """
        if not self._versions_to_build:
            _fail("No versions to build.")
        self._validate_output_paths()
        self._built_version: list[Version] = []

        with TemporaryDirectory(suffix="sphinx_versioned") as staging:
            assets_dir = prepare_assets(Path(self.versions.repo.working_dir), Path(staging))
            outputs = [(version, mkdtemp(dir=staging)) for version in self._versions_to_build]
            for version, target in outputs:
                log.info("Building %s", version.name)
                handlers = EventHandlers(
                    current_version=version.name,
                    versions=BuiltVersions(self._versions_to_build, current_version=version.name),
                    reset_intersphinx_mapping=self.config.get("reset_intersphinx_mapping", False),
                    floating_badge=self.config.get("floating_badge", False),
                    assets_dir=assets_dir,
                )
                try:
                    self._build(version.name, target, handlers)
                except SphinxError:
                    log.error("Build failed for %s", version.name)
                    raise SystemExit(-1)

            for version, target in outputs:
                destination = self._validate_version_path(Path(version.name))
                shutil.copytree(target, destination, dirs_exist_ok=True)
                self._built_version.append(version)
