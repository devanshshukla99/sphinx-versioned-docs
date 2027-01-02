import logging
from enum import StrEnum, auto
from pathlib import Path
from typing import Annotated

from rich.console import Console
from rich.logging import RichHandler
from typer import BadParameter, Exit, Option, Typer

from sphinx_versioned import __version__
from sphinx_versioned.build import BuildConfig, BuildPathError, VersionedDocs
from sphinx_versioned.lib import parse_branch_selection

log = logging.getLogger(__package__)
app = Typer(add_completion=False)


class LogLevel(StrEnum):
    DEBUG = auto()
    INFO = auto()
    WARNING = auto()
    ERROR = auto()
    CRITICAL = auto()


def show_version(value: bool) -> bool:
    """Prints package version."""
    if value:
        print(f"sphinx-versioned {__version__}")
        raise Exit()

    return value


@app.command(help="Build versioned Sphinx documentation.")
def main(
    chdir: Annotated[
        Path | None,
        Option(
            "--chdir",
            "-c",
            exists=True,
            file_okay=False,
            help="Working directory.",
            rich_help_panel="Project",
        ),
    ] = None,
    output_dir: Annotated[
        Path, Option("--output", "-o", help="Output directory.", rich_help_panel="Project")
    ] = Path("docs/_build"),
    git_root: Annotated[
        Path | None, Option(help="Git repository directory.", rich_help_panel="Project")
    ] = None,
    local_conf: Annotated[
        Path, Option(help="Path to Sphinx conf.py or its directory.", rich_help_panel="Project")
    ] = Path("docs/conf.py"),
    branches: Annotated[
        str | None,
        Option("--branch", "-b", help="Branch and tag patterns.", rich_help_panel="Version selection"),
    ] = None,
    main_branch: Annotated[
        str | None,
        Option(
            "--main-branch",
            "-m",
            help="Top-level redirect target.",
            show_default="main, or the active branch with --force",
            rich_help_panel="Version selection",
        ),
    ] = None,
    force_branches: Annotated[
        bool, Option("--force", help="Allow arbitrary Git revisions.", rich_help_panel="Version selection")
    ] = False,
    use_worktree: Annotated[
        bool,
        Option(
            "--worktree/--checkout",
            help="Build committed files in temporary detached worktrees. Use --checkout to switch revisions in place.",
            rich_help_panel="Build",
        ),
    ] = True,
    prebuild: Annotated[
        bool, Option(help="Pre-build docs to exclude failing versions.", rich_help_panel="Build")
    ] = True,
    floating_badge: Annotated[
        bool,
        Option(
            "--floating-badge",
            "--badge",
            help="Display the selector as a floating badge.",
            rich_help_panel="Build",
        ),
    ] = False,
    reset_intersphinx_mapping: Annotated[
        bool,
        Option(
            "--reset-intersphinx",
            help="Reset intersphinx mappings and disable prebuild.",
            rich_help_panel="Compatibility",
        ),
    ] = False,
    sphinx_compatibility: Annotated[
        bool,
        Option(
            "--sphinx-compatibility",
            help="Support legacy extensions that call app.add_stylesheet().",
            rich_help_panel="Compatibility",
        ),
    ] = False,
    quiet: Annotated[bool, Option(help="Suppress Sphinx build output.", rich_help_panel="Logging")] = True,
    verbose: Annotated[
        bool,
        Option("--verbose", "-v", help="Pass -vv to Sphinx. Overrides --quiet.", rich_help_panel="Logging"),
    ] = False,
    log_level: Annotated[
        LogLevel,
        Option("--log-level", case_sensitive=False, help="Set the logging level.", rich_help_panel="Logging"),
    ] = LogLevel.INFO,
    version: Annotated[
        bool,
        Option(
            "--version", callback=show_version, is_eager=True, help="Show the installed version and exit."
        ),
    ] = False,
) -> VersionedDocs:
    """Build and return versioned documentation using the :ref:`settings` CLI options."""
    handler = RichHandler(console=Console(stderr=True), show_time=False, show_path=False, highlighter=None)

    log.setLevel(log_level.name)
    log.propagate = False
    log.handlers.clear()
    log.addHandler(handler)

    select_branches, exclude_branches = parse_branch_selection(branches)

    try:
        config = BuildConfig(
            chdir=chdir,
            output_dir=output_dir,
            git_root=git_root,
            local_conf=local_conf,
            reset_intersphinx_mapping=reset_intersphinx_mapping,
            sphinx_compatibility=sphinx_compatibility,
            use_worktree=use_worktree,
            prebuild_branches=prebuild,
            select_branches=select_branches,
            exclude_branches=exclude_branches,
            main_branch=main_branch,
            floating_badge=floating_badge,
            quiet=quiet,
            verbose=verbose,
            force_branches=force_branches,
        )
        return VersionedDocs(config)
    except BuildPathError as exc:
        raise BadParameter(str(exc), param_hint=exc.option) from exc
