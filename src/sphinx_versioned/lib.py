"""Common objects used throughout the project."""

from __future__ import annotations

import logging
import re
from collections.abc import Generator
from contextlib import ExitStack, contextmanager
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

from sphinx import application, config
from sphinx.config import Config as SphinxConfig

if TYPE_CHECKING:
    from sphinx_versioned.sphinx_ import EventHandlers

log = logging.getLogger(__name__)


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
            patches.enter_context(
                patch.object(
                    application.Sphinx,
                    "add_stylesheet",
                    application.Sphinx.add_css_file,
                    create=True,
                )
            )

        if handlers is not None:
            patches.enter_context(patch.object(ConfigInject, "versioned_handlers", handlers, create=True))
            # Sphinx 9 reads Config from sphinx.config instead of sphinx.application.
            patches.enter_context(patch.object(application, "Config", ConfigInject))
            patches.enter_context(patch.object(config, "Config", ConfigInject))

        yield


def parse_branch_selection(
    branches: str | None,
) -> tuple[list[str], list[str]] | tuple[None, None]:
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

    selected, excluded = [], []

    for pattern in filter(None, re.split(r"[\s,|]+", branches)):
        if pattern.startswith("-"):
            excluded.append(pattern[1:])

        else:
            selected.append(pattern.removeprefix("+"))

    log.info("Selected branches: %s", selected)
    log.info("Excluded branches: %s", excluded)
    return selected, excluded
