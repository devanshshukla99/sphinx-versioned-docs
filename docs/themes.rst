.. _themes:

================
Supported themes
================

Each revision uses the ``html_theme`` from its own Sphinx configuration.

The selector lists the built tags and branches in a native HTML disclosure menu.

Links are relative to the generated page, so the documentation works offline and under any URL prefix.

Open the `theme gallery`_ to try the version selector in different themes.

The following themes have been tested and provide near-native integrations:

* ``sphinx_rtd_theme``
* ``pydata_sphinx_theme``
* ``sphinx_book_theme``
* ``furo``
* ``alabaster``
* ``sphinxawesome_theme``
* ``shibuya``
* ``sphinx_immaterial``

Sidebar integrations use the page's ``html_sidebars`` list.
Custom layouts must render the corresponding sidebar, navigation bar, or footer for the selector to appear.

The selector follows the surrounding theme's colors in light and dark modes.

Themes without a dedicated integration fall back to a floating badge in the lower-right corner of the page.
This fallback relies on the standard Sphinx ``footer`` template block and may not appear in custom layouts that omit it.

Use :option:`--floating-badge` to request the badge across all revisions.

.. _theme gallery: theme-gallery/index.html

.. |Build| image:: https://github.com/devanshshukla99/sphinx-versioned-docs/actions/workflows/main.yml/badge.svg
