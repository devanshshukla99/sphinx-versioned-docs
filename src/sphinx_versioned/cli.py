import logging
from enum import StrEnum, auto
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.logging import RichHandler

from sphinx_versioned.build import VersionedDocs
from sphinx_versioned.lib import parse_branch_selection

log = logging.getLogger(__package__)
app = typer.Typer(add_completion=False)


class LogLevel(StrEnum):
    DEBUG = auto()
    INFO = auto()
    WARNING = auto()
    ERROR = auto()
    CRITICAL = auto()


@app.command(help="Build versioned Sphinx documentation.")
def main(
    chdir: Annotated[
        Path | None,
        typer.Option(
            "--chdir",
            "-c",
            exists=True,
            file_okay=False,
            help="Working directory.",
        ),
    ] = None,
    output_dir: Annotated[
        Path,
        typer.Option("--output", "-O", file_okay=False, help="Output directory."),
    ] = Path("docs/_build"),
    git_root: Annotated[
        Path | None,
        typer.Option("--git-root", file_okay=False, help="Git repository directory."),
    ] = None,
    local_conf: Annotated[
        Path,
        typer.Option("--local-conf", help="Path to Sphinx conf.py."),
    ] = Path("docs/conf.py"),
    reset_intersphinx_mapping: Annotated[
        bool,
        typer.Option(
            "--reset-intersphinx",
            "-rI",
            help="Reset intersphinx mappings (workaround for issue #17).",
        ),
    ] = False,
    sphinx_compatibility: Annotated[
        bool,
        typer.Option(
            "--sphinx-compatibility",
            "-Sc",
            help="Enable compatibility patches for older Sphinx extensions.",
        ),
    ] = False,
    prebuild: Annotated[
        bool, typer.Option(help="Pre-build documentation to exclude failing versions.")
    ] = True,
    branches: Annotated[
        str | None,
        typer.Option("--branch", "-b", help="Branch and tag selection patterns."),
    ] = None,
    main_branch: Annotated[
        str | None,
        typer.Option(
            "--main-branch",
            "-m",
            help="Version to which the top-level index redirects.",
            show_default="main",
        ),
    ] = None,
    floating_badge: Annotated[
        bool,
        typer.Option(
            "--floating-badge",
            "--badge",
            help="Display the version selector as a floating badge.",
        ),
    ] = False,
    quite: Annotated[bool, typer.Option(help="Suppress Sphinx build output.")] = True,
    verbose: Annotated[bool, typer.Option("--verbose", "-v", help="Enable verbose Sphinx output.")] = False,
    loglevel: Annotated[
        LogLevel,
        typer.Option(
            "--log",
            "-log",
            case_sensitive=False,
            help="Set the logging level.",
        ),
    ] = LogLevel.INFO,
    force_branches: Annotated[
        bool,
        typer.Option("--force", help="Allow building arbitrary Git revisions."),
    ] = False,
) -> VersionedDocs:
    handler = RichHandler(console=Console(stderr=True), show_time=False, show_path=False, highlighter=None)

    log.setLevel(loglevel.name)
    log.propagate = False
    log.handlers.clear()
    log.addHandler(handler)

    select_branches, exclude_branches = parse_branch_selection(branches)

    if reset_intersphinx_mapping:
        log.warning("Forcing --no-prebuild")
        prebuild = False

    return VersionedDocs(
        {
            "chdir": chdir,
            "sphinx_compatibility": sphinx_compatibility,
            "reset_intersphinx_mapping": reset_intersphinx_mapping,
            "floating_badge": floating_badge,
            "output_dir": output_dir,
            "git_root": git_root,
            "local_conf": local_conf,
            "prebuild_branches": prebuild,
            "select_branches": select_branches,
            "exclude_branches": exclude_branches,
            "main_branch": main_branch,
            "quite": quite,
            "verbose": verbose,
            "force_branches": force_branches,
        }
    )
