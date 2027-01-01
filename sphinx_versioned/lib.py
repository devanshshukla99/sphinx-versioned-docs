"""Common objects used throughout the project."""

from __future__ import annotations

import re
from collections.abc import Generator
from contextlib import ExitStack, contextmanager
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

from sphinx import application, config
from sphinx.builders.html import StandaloneHTMLBuilder
from sphinx.config import Config as SphinxConfig

if TYPE_CHECKING:
    from sphinx_versioned.sphinx_ import EventHandlers


class ConfigInject(SphinxConfig):
    """Inject this extension into `self.extensions`. Append after user's extensions unless already configured."""

    def __init__(self, config: dict[str, Any] | None = None, overrides: dict[str, Any] | None = None) -> None:
        super().__init__(config, overrides)
        extension = "sphinx_versioned.sphinx_"
        if extension not in self.extensions:
            self.extensions = [*self.extensions, extension]


@contextmanager
def sphinx_environment(
    handlers: EventHandlers | None,
    compatibility: bool = False,
) -> Generator[None]:
    """Restore Sphinx patches when the build exits, including on failure.

    The patches affect the entire Python process while active. Run builds
    sequentially or use separate processes for concurrent builds.
    """
    with ExitStack() as patches:
        if compatibility:
            sphinx = application.Sphinx
            patches.enter_context(patch.object(sphinx, "add_stylesheet", sphinx.add_css_file, create=True))

        # Sphinx Awesome replaces these methods globally during theme setup.
        # Restore them before the next revision loads its own configuration.
        patches.enter_context(
            patch.multiple(
                StandaloneHTMLBuilder,
                init_css_files=StandaloneHTMLBuilder.init_css_files,
                init_highlighter=StandaloneHTMLBuilder.init_highlighter,
                create_pygments_style_file=StandaloneHTMLBuilder.create_pygments_style_file,
            )
        )

        if handlers is not None:
            patches.enter_context(patch.object(ConfigInject, "versioned_handlers", handlers, create=True))
            # Sphinx 9 reads Config from sphinx.config instead of sphinx.application.
            patches.enter_context(patch.object(application, "Config", ConfigInject))
            patches.enter_context(patch.object(config, "Config", ConfigInject))

        yield


def parse_branch_selection(branches: str | None) -> tuple[list[str], list[str]] | tuple[None, None]:
    """
    Parse the CLI-argument string to either select the branch/tag or exclude it.

    Returns (:class:`None`, :class:`None`) if the input is None or empty.

    Parameters
    ----------
    branches : :class:`str` or :class:`None`
        Input CLI-argument.

    Returns
    -------
    select_branches, exclude_branches : :class:`list`, :class:`list` or (:class:`None`, :class:`None`)
    """
    if not branches:
        return None, None

    selected: list[str] = []
    excluded: list[str] = []

    for pattern in re.findall(r"[^\s,|]+", branches):
        if pattern.startswith("-"):
            excluded.append(pattern[1:])
        else:
            selected.append(pattern.removeprefix("+"))

    return selected, excluded
