"""Common objects used throughout the project."""

import os
import re
import atexit
import shutil
import weakref
import tempfile
import functools

import logging

log = logging.getLogger(__name__)

from sphinx import application
from sphinx.config import Config as SphinxConfig


class ConfigInject(SphinxConfig):
    """Inject this extension into `self.extensions`. Append after user's extensions."""

    def __init__(self, *args):
        super(ConfigInject, self).__init__(*args)
        self.extensions.append("sphinx_versioned.sphinx_")

    pass


class HandledError(Exception):
    """Abort the program."""

    def __init__(self):
        """Constructor."""
        super(HandledError, self).__init__(None)

    def show(self, **_):
        """Error messages should be logged before raising this exception."""
        log.critical("Failure.")

    pass


def mp_sphinx_compatibility() -> bool:
    """
    Monkeypatches :meth:`sphinx.application.Sphinx.add_stylesheet` -> :meth:`sphinx.application.Sphinx.add_css_file`
    to add compatibility for versions using older sphinx
    """
    log.info("Monkeypatching older sphinx app.add_stylesheet -> app.add_css_file")
    application.Sphinx.add_stylesheet = application.Sphinx.add_css_file

    return True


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
