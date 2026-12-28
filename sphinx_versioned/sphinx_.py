"""Interface with Sphinx."""

import logging
import os
from dataclasses import dataclass, field

from sphinx.jinja2glue import SphinxFileSystemLoader
from sphinx.util.fileutil import copy_asset_file

from sphinx_versioned._version import __version__
from sphinx_versioned.versions import BuiltVersions

log = logging.getLogger(__name__)


STATIC_DIR = os.path.join(os.path.dirname(__file__), "_static")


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
    assets_to_copy : :class:`set`
        Assets to copy to the output directory.
    """

    current_version: str | None = None
    versions: BuiltVersions | None = None
    reset_intersphinx_mapping: bool = False
    floating_badge: bool = False
    assets_to_copy: set[str] = field(default_factory=set)

    # Themes which do not require the additional `_rtd_versions.js` script file.
    _FLYOUT_NOSCRIPT_THEMES = ("sphinx_rtd_theme",)

    def builder_inited(self, app) -> None:
        """Update the Sphinx builder.

        Parameters
        ----------
        app : :class:`sphinx.application.Sphinx`
            Sphinx application object.
        """
        # Add this extension's _templates directory to Sphinx.
        templates_dir = os.path.join(os.path.dirname(__file__), "_templates")
        log.debug("Templates dir: %s", templates_dir)
        if app.builder.name != "latex":
            app.builder.templates.pathchain.insert(0, templates_dir)
            app.builder.templates.loaders.insert(0, SphinxFileSystemLoader(templates_dir))
            app.builder.templates.templatepathlen += 1

        log.info("Theme: %s", app.config.html_theme)

        # Add css properties to bold currently-active branch/tag
        app.add_css_file("_rst_properties.css")
        self.assets_to_copy.add("_rst_properties.css")

        # Insert flyout script
        if app.config.html_theme not in self._FLYOUT_NOSCRIPT_THEMES:
            app.add_js_file("_rtd_versions.js")
            app.add_css_file("badge_only.css")
            self.assets_to_copy.add("_rtd_versions.js")
            self.assets_to_copy.add("badge_only.css")
            self.assets_to_copy.add("fontawesome-webfont.woff")

    def builder_finished_tasks(self, app, exc) -> None:
        """Method to execute tasks after the sphinx builder is finished.

        Parameters
        ----------
        app : :class:`sphinx.application.Sphinx`
            Sphinx application object.
        exc : :class:`Exception`
            Exception.
        """
        if self.reset_intersphinx_mapping:
            log.debug("Reset intersphinx mappings")
            for key, value in app.config.intersphinx_mapping.values():
                app.config.intersphinx_mapping[key] = value
            log.debug(app.config.intersphinx_mapping)

        if app.builder.format == "html" and not exc:
            staticdir = os.path.join(app.builder.outdir, "_static")

            for asset in self.assets_to_copy:
                copy_asset_file(f"{STATIC_DIR}/{asset}", staticdir)
                log.debug("copying `%s`: %s/%s to %s", asset, STATIC_DIR, asset, staticdir)

    def html_page_context(self, app, pagename, templatename, context, doctree) -> None:
        """Update the Jinja2 HTML context, exposes the Versions class instance to it.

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
        context["current_version"] = self.current_version
        context["project_url"] = app.config.sv_project_url
        context["versions"] = self.versions
        context["floating_badge"] = self.floating_badge

        # Relative path to master_doc
        relpath = (pagename.count("/")) * "../"
        context["relpath"] = relpath


def setup(app) -> dict:
    """Called by Sphinx during phase 0 (initialization).

    Parameters
    ----------
    app : :class:`sphinx.application.Sphinx`
        Sphinx application object.

    Returns
    -------
    extension version : :class:`dict`
    """
    # Needed for banner.
    if not app.config.html_static_path:
        app.config.html_static_path.append(STATIC_DIR)

    # Tell Sphinx which config values can be set by the user.
    app.add_config_value("sv_project_url", None, "html")

    handlers = getattr(app.config, "versioned_handlers", None) or EventHandlers()
    app.connect("builder-inited", handlers.builder_inited)
    app.connect("html-page-context", handlers.html_page_context)
    app.connect("build-finished", handlers.builder_finished_tasks)
    return {"version": __version__}
