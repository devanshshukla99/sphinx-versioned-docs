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

# Read the Docs includes versions.html directly. Other themes expose component
# lists in the page context or a Jinja footer block.
THEME_HOOKS = {
    "alabaster": "sidebars",
    "furo": "sidebars",
    "pydata_sphinx_theme": "theme_navbar_end",
    "shibuya": "sidebars",
    "sphinx_book_theme": "sidebars",
    "sphinx_immaterial": "footer",
    "sphinx_rtd_theme": "versions",
    "sphinxawesome_theme": "sidebars",
}


PYDATA_LAYOUT_SLOTS = (
    "theme_navbar_start",
    "theme_navbar_center",
    "theme_navbar_persistent",
    "theme_navbar_end",
    "theme_article_header_start",
    "theme_article_header_end",
    "theme_article_footer_items",
    "theme_content_footer_items",
    "theme_footer_start",
    "theme_footer_center",
    "theme_footer_end",
    "theme_primary_sidebar_end",
    "sidebars",
    "secondary_sidebar_items",
)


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
        """Reserve the versions.html override for the Read the Docs theme."""
        templates = self.assets_dir / "_templates"
        config.templates_path = [*config.templates_path, str(templates)]
        if config.html_theme == "sphinx_rtd_theme":
            config.templates_path.insert(0, str(templates / "rtd"))

    def _placement(self, app: Sphinx) -> str:
        """Read the Docs supports both selector styles in its versions slot."""
        hook = THEME_HOOKS.get(app.config.html_theme, "badge")
        if self.floating_badge and hook != "versions":
            return "badge"
        return hook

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
        if self._placement(app) == "badge":
            assets.insert(0, "badge_only.css")

        for name in assets:
            app.add_css_file(name)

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
    ) -> str | None:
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
        hook = self._placement(app)
        context.update(
            svd_current_version=self.current_version,
            svd_project_url=app.config.sv_project_url,
            svd_versions=self.versions,
            svd_floating_badge=self.floating_badge or hook == "badge",
            svd_integrated=hook not in {"badge", "versions"},
            svd_relpath="../" * pagename.count("/"),
        )

        items: list[str]
        if hook == "theme_navbar_end":
            items = context.get(hook) or []
            # PyData normalizes component names before this handler runs.
            native_switcher = context.get("theme_switcher") and any(
                "version-switcher.html" in (context.get(slot) or []) for slot in PYDATA_LAYOUT_SLOTS
            )
            if native_switcher:
                log.info(
                    "Skipping generated selector on %s because the native PyData version switcher takes precedence",
                    pagename,
                )
            else:
                context[hook] = [*items, "svd-pydata.html"]

        elif hook == "sidebars":
            context[hook] = [*(context.get(hook) or []), "svd-selector.html"]

        elif hook != "versions":
            context["svd_parent"] = templatename
            return "svd-footer.html"

        return None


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
    app.connect("html-page-context", handlers.html_page_context, priority=900)

    if handlers.reset_intersphinx_mapping:
        app.connect("build-finished", handlers.restore_intersphinx_mapping)

    return {"version": __version__}
