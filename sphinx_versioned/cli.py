import logging
from enum import StrEnum, auto
from pathlib import Path
from typing import Annotated

from rich.console import Console
from rich.logging import RichHandler
from typer import BadParameter, Option, Typer

from sphinx_versioned.build import BuildConfig, VersionedDocs
from sphinx_versioned.lib import parse_branch_selection

log = logging.getLogger(__package__)
app = Typer(add_completion=False)


class LogLevel(StrEnum):
    DEBUG = auto()
    INFO = auto()
    WARNING = auto()
    ERROR = auto()
    CRITICAL = auto()


@app.command(help="Build versioned Sphinx documentation.")
def main(
    chdir: Annotated[
        Path | None, Option("--chdir", "-c", exists=True, file_okay=False, help="Working directory.")
    ] = None,
    output_dir: Annotated[Path, Option("--output", "-O", readable=False, help="Output directory.")] = Path(
        "docs/_build"
    ),
    git_root: Annotated[Path | None, Option(readable=False, help="Git repository directory.")] = None,
    local_conf: Annotated[Path, Option(help="Path to Sphinx conf.py.")] = Path("docs/conf.py"),
    reset_intersphinx_mapping: Annotated[
        bool, Option("--reset-intersphinx", "-rI", help="Reset intersphinx mappings after each build.")
    ] = False,
    sphinx_compatibility: Annotated[
        bool, Option("--sphinx-compatibility", "-Sc", help="Support older Sphinx extensions.")
    ] = False,
    prebuild: Annotated[bool, Option(help="Pre-build docs to exclude failing versions.")] = True,
    branches: Annotated[str | None, Option("--branch", "-b", help="Branch and tag patterns.")] = None,
    main_branch: Annotated[
        str | None, Option("--main-branch", "-m", help="Top-level redirect target.", show_default="main")
    ] = None,
    floating_badge: Annotated[
        bool, Option("--floating-badge", "--badge", help="Display the version selector as a floating badge.")
    ] = False,
    quite: Annotated[bool, Option(help="Suppress Sphinx build output.")] = True,
    verbose: Annotated[
        bool, Option("--verbose", "-v", help="Pass -vv directly to Sphinx for verbose output.")
    ] = False,
    loglevel: Annotated[
        LogLevel, Option("--log", "-log", case_sensitive=False, help="Set the logging level.")
    ] = LogLevel.INFO,
    force_branches: Annotated[bool, Option("--force", help="Allow arbitrary Git revisions.")] = False,
) -> VersionedDocs:
    """
    Typer application for initializing the ``sphinx-versioned`` build.

    Parameters
    ----------
    chdir : :class:`pathlib.Path` or None
        Make this the current working directory before running. [Default = `None`]
    output_dir : :class:`pathlib.Path`
        Output directory. [Default = 'docs/_build']
    git_root : :class:`pathlib.Path` or None
        Path to directory in the local repo. Default is CWD.
    local_conf : :class:`pathlib.Path`
        Path to ``conf.py`` for ``sphinx-versioned`` to read config from.
    reset_intersphinx_mapping : :class:`bool`
        Reset intersphinx mapping after each build (issue #17). Disables pre-builds.
    sphinx_compatibility : :class:`bool`
        Adds compatibility for older Sphinx extensions by monkey patching ``add_stylesheet``.
    prebuild : :class:`bool`
        Pre-builds the documentation. Use ``--no-prebuild`` to skip this step. [Default = `True`]
    branches : :class:`str` or None
        Build docs for specific branches and tags. [Default = `None`]
    main_branch : :class:`str` or None
        Main branch to which the top-level ``index.html`` redirects.
        Defaults to ``main`` or the active revision with ``--force``.
    floating_badge : :class:`bool`
        Turns the version selector menu into a floating badge. [Default = `False`]
    quite : :class:`bool`
        Suppress output from Sphinx. Use ``--no-quite`` to get output from Sphinx. [Default = `True`]
    verbose : :class:`bool`
        Pass ``-vv`` directly to Sphinx for verbose output. [Default = `False`]
    loglevel : :class:`LogLevel`
        Provide logging level, for example ``--log debug``. [Default = 'info']
    force_branches : :class:`bool`
        Force branch selection. Use this option to build detached head/commits. [Default = `False`]

    Returns
    -------
    :class:`sphinx_versioned.build.VersionedDocs`
    """
    handler = RichHandler(console=Console(stderr=True), show_time=False, show_path=False, highlighter=None)

    log.setLevel(loglevel.name)
    log.propagate = False
    log.handlers.clear()
    log.addHandler(handler)

    base = chdir or Path.cwd()
    for option, path in (("--output", output_dir), ("--git-root", git_root)):
        if path is None:
            continue

        directory = base / path
        if directory.exists() and not directory.is_dir():
            raise BadParameter(f"{directory} is not a directory.", param_hint=option)

    select_branches, exclude_branches = parse_branch_selection(branches)

    if reset_intersphinx_mapping:
        log.warning("Forcing --no-prebuild")
        prebuild = False

    config = BuildConfig(
        chdir=chdir,
        output_dir=output_dir,
        git_root=git_root,
        local_conf=local_conf,
        reset_intersphinx_mapping=reset_intersphinx_mapping,
        sphinx_compatibility=sphinx_compatibility,
        prebuild_branches=prebuild,
        select_branches=select_branches,
        exclude_branches=exclude_branches,
        main_branch=main_branch,
        floating_badge=floating_badge,
        quite=quite,
        verbose=verbose,
        force_branches=force_branches,
    )
    return VersionedDocs(config)
