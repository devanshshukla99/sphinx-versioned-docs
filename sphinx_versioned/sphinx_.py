"""Interface with Sphinx."""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from docutils.nodes import document
from sphinx.application import Sphinx
from sphinx.config import Config

from sphinx_versioned._version import __version__
from sphinx_versioned.versions import BuiltVersions

log = logging.getLogger(__name__)


PACKAGE_DIR = Path(__file__).parent
TEMPLATES_DIR = PACKAGE_DIR / "_templates"
STATIC_DIR = PACKAGE_DIR / "_static"


def config_inited(app: Sphinx, config: Config) -> None:
    """Give the packaged versions.html precedence over project and theme templates."""
    templates = str(TEMPLATES_DIR)
    config.templates_path = [templates] + [path for path in config.templates_path if path != templates]


@dataclass
class EventHandlers:
    """Holds Sphinx event handlers for one Sphinx application.

    Parameters
    ----------
    current_version : :class:`str` or None
        Current version being built.
    versions : :class:`sphinx_versioned.versions.BuiltVersions` or None
        Versions to be linked in the badge.
    reset_intersphinx_mapping : :class:`bool`
        Reset intersphinx mapping after each build.
    floating_badge : :class:`bool`
        Turns the version selector menu into a floating badge.
    """

    current_version: str | None = None
    versions: BuiltVersions | None = None
    reset_intersphinx_mapping: bool = False
    floating_badge: bool = False

    # Themes which do not require the additional `_rtd_versions.js` script file.
    _FLYOUT_NOSCRIPT_THEMES = ("sphinx_rtd_theme",)

    def builder_inited(self, app: Sphinx) -> None:
        """Register HTML assets after project files so packaged assets win name conflicts."""
        if app.builder.format != "html":
            return

        assets = ["_rst_properties.css"]
        app.add_css_file("_rst_properties.css")
        if app.config.html_theme not in self._FLYOUT_NOSCRIPT_THEMES:
            app.add_js_file("_rtd_versions.js")
            app.add_css_file("badge_only.css")
            assets.extend(["_rtd_versions.js", "badge_only.css", "fontawesome-webfont.woff"])

        # Needed for banner.
        app.config.html_static_path = [
            *app.config.html_static_path,
            *(str(STATIC_DIR / name) for name in assets),
        ]

    def restore_intersphinx_mapping(self, app: Sphinx, exc: Exception | None) -> None:
        """Restore legacy intersphinx mappings after the build."""
        log.debug("Reset intersphinx mappings")

        mapping = getattr(app.config, "intersphinx_mapping", None)
        if mapping:
            mapping.update(dict(mapping.values()))

    def html_page_context(
        self,
        app: Sphinx,
        pagename: str,
        templatename: str,
        context: dict[str, Any],
        doctree: document | None,
    ) -> None:
        """Add version navigation to the theme footer or sidebar.

        Parameters
        ----------
        app : :class:`sphinx.application.Sphinx`
            Sphinx application object.
        pagename : :class:`str`
            Name of the page being rendered (without .html or any file extension).
        templatename : :class:`str`
            Page name with .html.
        context : :class:`dict`
            Jinja2 HTML context.
        doctree : :class:`docutils.nodes.document`
            Tree of docutils nodes.
        """
        # If there's a footer element within the theme, then use it for the injected version selector menu,
        if context.get("theme_footer_start"):
            context["theme_footer_start"] += ", versions"
        # otherwise append it to the sidebars.
        else:
            context["sidebars"].append("versions.html")

        # Update Jinja2 context.
        context.update(
            current_version=self.current_version,
            project_url=app.config.sv_project_url,
            versions=self.versions,
            floating_badge=self.floating_badge,
            # Relative path to master_doc
            relpath="../" * pagename.count("/"),
        )


def setup(app: Sphinx) -> dict[str, str]:
    """Register the version selector and its Sphinx event handlers."""
    # Tell Sphinx which config values can be set by the user.
    app.add_config_value("sv_project_url", None, "html")

    handlers = getattr(app.config, "versioned_handlers", None) or EventHandlers()

    app.connect("config-inited", config_inited)
    app.connect("builder-inited", handlers.builder_inited)
    app.connect("html-page-context", handlers.html_page_context)

    if handlers.reset_intersphinx_mapping:
        app.connect("build-finished", handlers.restore_intersphinx_mapping)

    return {"version": __version__}
