import fnmatch
import logging
import shutil
from contextlib import chdir, nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NotRequired, TypedDict

from rich import print as rich_print
from rich.text import Text
from sphinx.cmd.build import build_main
from sphinx.errors import SphinxError

from sphinx_versioned.lib import sphinx_environment
from sphinx_versioned.sphinx_ import EventHandlers
from sphinx_versioned.versions import BuiltVersions, GitVersions, PseudoBranch, Version

log = logging.getLogger(__name__)


class BuildConfig(TypedDict):
    """Options accepted by :class:`~sphinx_versioned.build.VersionedDocs`."""

    git_root: str | Path | None
    output_dir: str | Path
    local_conf: str | Path
    force_branches: bool
    quite: bool
    verbose: bool
    chdir: NotRequired[str | Path | None]
    main_branch: NotRequired[str | None]
    select_branches: NotRequired[list[str] | None]
    exclude_branches: NotRequired[list[str] | None]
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

    available = {version.name: version for version in versions}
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

    return list(selected.values())


class VersionedDocs:
    """Handles main build workflow.

    Chronologically, the :meth:`~sphinx_versioned.__init__` first parses the config
    (input parameters via a :class:`dict`) and then handles various paths, like current
    workding directory, source directory and output directory.
    Further, it selects the branches to pre-build/build then finally generates the
    top-level ``index.html`` file.

    Parameters
    ----------
    config : :class:`dict`
    """

    def __init__(self, config: BuildConfig, debug: bool = False) -> None:
        self.config = config
        directory = config.get("chdir")

        self.chdir = Path(directory).absolute() if directory else Path.cwd()
        base = self.chdir if directory else Path()
        self.output_dir = base / config["output_dir"]
        self.local_conf = base / config["local_conf"]

        with chdir(self.chdir) if directory else nullcontext():
            self._run(debug)

    def _run(self, debug: bool) -> None:
        config = self.config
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

        if not self._versions_to_build:
            log.error("No versions to build.")
            raise SystemExit(1)

        self.build()

        # Adds a top-level `index.html` in `output_dir` which redirects to `output_dir`/`main-branch`/index.html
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
        args = ("-Q",) if self.config["quite"] else ()
        return (*args, "-vv") if self.config["verbose"] else args

    def _handle_paths(self) -> None:
        """Method to handle cwd and path for local config, as well as, configure
        :class:`~sphinx_versioned.versions.GitVersions` and the output directory.
        """
        log.debug("Working directory %s", self.chdir)

        self.versions = GitVersions(self.config["git_root"], self.force_branches)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        if self.local_conf.name != "conf.py":
            self.local_conf = self.local_conf / "conf.py"

        if not self.local_conf.exists():
            log.error("conf.py does not exist at %s", self.local_conf)
            raise FileNotFoundError(f"conf.py not found at {self.local_conf.parent}")

        log.info("located conf.py")

    def _generate_top_level_index(self) -> None:
        """Generate a top-level ``index.html`` which redirects to the main-branch version specified
        via ``main_branch``.
        """
        if self.main_branch not in [x.name for x in self._built_version]:
            log.critical(
                f"main branch `{self.main_branch}` not found!! / not building `{self.main_branch}`; "
                "top-level `index.html` will not be generated!"
            )
            return

        log.info("main branch: `%s`; generating top-level `index.html`", self.main_branch)
        with open(self.output_dir / "index.html", "w") as findex:
            findex.write(f"""
                <!DOCTYPE html>
                <html>
                <head>
                <meta http-equiv="refresh" content="0; url =
                {self.main_branch}/index.html" />
                </head>
            """)

    def _build(self, name: str, versions: BuiltVersions | None = None) -> None:
        """Internal build method which carries out the pre-build or build
        inside a temporary directory, then copies the files to the output directory
        if it's not a pre-build.

        Parameters
        ----------
        name : :class:`str`
            Branch, tag or commit to build.
        versions : :class:`sphinx_versioned.versions.BuiltVersions` or None
            Versions to link in the flyout menu. Omit for a pre-build.
        """
        with (
            self.versions.checked_out(name),
            TemporaryDirectory(suffix="sphinx_versioned") as target,
        ):
            handlers = None
            if versions is not None:
                handlers = EventHandlers(
                    current_version=name,
                    versions=versions,
                    reset_intersphinx_mapping=self.config.get("reset_intersphinx_mapping", False),
                    floating_badge=self.config.get("floating_badge", False),
                )

            with sphinx_environment(handlers, self.config.get("sphinx_compatibility", False)):
                if build_main((str(self.local_conf.parent), target, *self._additional_args)) != 0:
                    raise SphinxError

            if versions is not None:
                shutil.copytree(target, self.output_dir / name, dirs_exist_ok=True)

    def prebuild(self) -> None:
        """Pre-build workflow.

        When enabled, pre-build the selected branches in a temporary environment
        and pass on the branches which build successfully with vanilla sphinx-build.

        The method carries out the transaction via the internal build method
        :meth:`~sphinx_versioned.build.VersionedDocs._build`.
        """
        if not self.prebuild_branches:
            self._versions_to_build = self._versions_to_pre_build
            return

        self._versions_to_build = []
        for tag in self._versions_to_pre_build:
            log.info("pre-building: %s", tag.name)
            try:
                self._build(tag.name)
            except SphinxError:
                log.critical("Pre-build failed for %s", tag.name)
            else:
                self._versions_to_build.append(tag)

    def build(self) -> None:
        """Build workflow.

        Build the branch in a temporary directory with the modified
        :class:`sphinx_versioned.lib.ConfigInject` and inject the versions flyout menu into the
        footer or the sidebars.

        The method carries out the transaction via the internal build method
        :meth:`~sphinx_versioned.build.VersionedDocs._build`.
        """
        self._built_version: list[Version] = []

        for tag in self._versions_to_build:
            log.info("Building: %s", tag.name)

            try:
                versions = BuiltVersions(self._versions_to_build, current_version=tag.name)
                self._build(tag.name, versions)
            except SphinxError:
                log.error("build failed for %s", tag.name)
                raise SystemExit(-1)

            self._built_version.append(tag)
