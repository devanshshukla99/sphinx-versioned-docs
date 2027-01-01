"""Interface with Sphinx."""

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from docutils.nodes import document
from sphinx.application import Sphinx
from sphinx.config import Config
from sphinx.util import logging
from sphinx.util.fileutil import copy_asset_file

from sphinx_versioned._version import __version__
from sphinx_versioned.versions import BuiltVersions

PACKAGE_DIR = Path(__file__).parent
log = logging.getLogger(__name__)


def prepare_assets(repo_root: Path, staging: Path) -> Path:
    """Keep the selector available when a checkout replaces an editable installation."""
    if not PACKAGE_DIR.resolve().is_relative_to(repo_root.resolve()):
        return PACKAGE_DIR

    for name in ("_templates", "_static"):
        shutil.copytree(PACKAGE_DIR / name, staging / name)

    return staging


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
    assets_dir : :class:`pathlib.Path`
        Directory containing the selector templates and static files.
    """

    current_version: str | None = None
    versions: BuiltVersions | None = None
    reset_intersphinx_mapping: bool = False
    floating_badge: bool = False
    assets_dir: Path = PACKAGE_DIR

    def config_inited(self, app: Sphinx, config: Config) -> None:
        """Give the packaged versions.html precedence over project and theme templates."""
        templates = str(self.assets_dir / "_templates")
        config.templates_path = [templates] + [path for path in config.templates_path if path != templates]

    def builder_inited(self, app: Sphinx) -> None:
        """Update the Sphinx builder.

        Register the selector after project static files and check for later overwrites.

        Parameters
        ----------
        app : :class:`sphinx.application.Sphinx`
            Sphinx application object.
        """
        if app.builder.format != "html":
            log.info("Skipping version selector assets for %s output", app.builder.format)
            return

        assets = ["_rst_properties.css"]
        app.add_css_file("_rst_properties.css")

        # The Read the Docs theme provides its own flyout.
        if app.config.html_theme != "sphinx_rtd_theme":
            app.add_js_file("_rtd_versions.js")
            app.add_css_file("badge_only.css")
            assets.extend(["_rtd_versions.js", "badge_only.css", "fontawesome-webfont.woff"])

        static = self.assets_dir / "_static"
        app.config.html_static_path = [*app.config.html_static_path, *(str(static / name) for name in assets)]

        def check_assets(app: Sphinx, exc: Exception | None) -> None:
            # Sphinx skips identical files and warns if html_extra_path replaced an asset.
            if exc is not None:
                return

            for name in assets:
                copy_asset_file(static / name, app.outdir / "_static" / name)

        app.connect("build-finished", check_assets, priority=900)

    def restore_intersphinx_mapping(self, app: Sphinx, exc: Exception | None) -> None:
        """Restore legacy intersphinx mappings after the build."""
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
            Name of the template used to render the page.
        context : :class:`dict`
            Jinja2 HTML context.
        doctree : :class:`docutils.nodes.document` or None
            Tree of docutils nodes.
        """
        if context.get("theme_footer_start"):
            context["theme_footer_start"] += ", versions"
        else:
            context["sidebars"].append("versions.html")

        context.update(
            current_version=self.current_version,
            project_url=app.config.sv_project_url,
            versions=self.versions,
            floating_badge=self.floating_badge,
            relpath="../" * pagename.count("/"),
        )


def setup(app: Sphinx) -> dict[str, str]:
    """Called by Sphinx during phase 0 (initialization).

    Register the version selector and its Sphinx event handlers.

    Parameters
    ----------
    app : :class:`sphinx.application.Sphinx`
        Sphinx application object.

    Returns
    -------
    extension version : :class:`dict`
    """
    app.add_config_value("sv_project_url", None, "html")

    handlers = getattr(app.config, "versioned_handlers", None) or EventHandlers()

    app.connect("config-inited", handlers.config_inited)
    app.connect("builder-inited", handlers.builder_inited)
    app.connect("html-page-context", handlers.html_page_context)

    if handlers.reset_intersphinx_mapping:
        app.connect("build-finished", handlers.restore_intersphinx_mapping)

    return {"version": __version__}
