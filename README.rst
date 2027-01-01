=====================
sphinx-versioned-docs
=====================

|build| |docs| |pypi-version| |python-versions| |license|

|pypi-downloads| |conda-version| |conda-downloads|

Build and self-host versioned Sphinx documentation from Git branches and tags.

``sphinx-versioned-docs`` builds documentation for multiple Git revisions into temp directories and integrates a version selector into the generated documentation.

The resulting static HTML can be hosted on GitHub Pages, GitLab Pages or any other static web hosting service.

Theme gallery
=============

Open the `theme gallery`_ and choose a branch in the version selector to see the same Sphinx project in a different theme.

.. image:: docs/_static/sample_sphinx_rtd_theme.png
   :width: 800
   :alt: Sphinx Theme Gallery in the Read the Docs theme with the version selector open to all six branches.
   :target: `theme gallery`_

To preview the gallery locally, run these commands from the repository root in an activated virtual environment:

.. code-block:: bash

   python -m pip install '.[themes]'
   python tools/build_theme_gallery.py
   python -m http.server 8000 --directory _build/theme-gallery


Features
========

- Build documentation for multiple git tags and branches
- Select and exclude versions using patterns
- Integrate a version selector into your sphinx theme; or display it as a floating badge

Installation
============

Install ``sphinx-versioned-docs`` in your documentation environment:

.. code-block:: bash

   python -m pip install sphinx-versioned-docs

Alternatively, install it through conda-forge:

.. code-block:: bash

   conda install -c conda-forge sphinx-versioned-docs

Quick start
===========

If your Git repository contains a Sphinx project with its configuration at ``docs/conf.py``, simply run:

.. code-block:: bash

   sphinx-versioned

The generated documentation is placed in ``docs/_build`` by default, with each version in its own directory.

To customize the output directory:

.. code-block:: bash

   sphinx-versioned --output public

To build release tags matching a pattern and redirect visitors to a specific version, for example:

.. code-block:: bash

   sphinx-versioned --branch "v*" --main-branch v2.0.0

To display the version selector as a floating badge:

.. code-block:: bash

   sphinx-versioned --floating-badge

Command-line interface
======================

Run the following command to see all available options:

.. code-block:: bash

   sphinx-versioned --help

For more information on configuration, supported themes and usage, see the `documentation`_.

Acknowledgements
================

This project originated as a fork of `Smile-SA/sphinx-versions <https://github.com/Smile-SA/sphinx-versions>`_ with significant changes.


.. |python-versions| image:: https://img.shields.io/pypi/pyversions/sphinx-versioned-docs.svg?logo=python&logoColor=FBE072
    :target: https://pypi.org/project/sphinx-versioned-docs/
    :alt: Python versions supported

.. |license| image:: https://img.shields.io/pypi/l/sphinx-versioned-docs
    :target: https://pypi.org/project/sphinx-versioned-docs/
    :alt: License

.. |build| image:: https://github.com/devanshshukla99/sphinx-versioned-docs/actions/workflows/main.yml/badge.svg
   :target: https://github.com/devanshshukla99/sphinx-versioned-docs/actions/workflows/main.yml
   :alt: CI

.. |docs| image:: https://readthedocs.org/projects/sphinx-versioned-docs/badge/?version=latest
    :target: https://sphinx-versioned-docs.readthedocs.io/en/latest/?badge=latest
    :alt: Documentation Status

.. |pypi-version| image:: https://img.shields.io/pypi/v/sphinx-versioned-docs
    :target: https://pypi.org/project/sphinx-versioned-docs/
    :alt: PyPI - Version

.. |conda-version| image:: https://anaconda.org/conda-forge/sphinx-versioned-docs/badges/version.svg
    :target: https://anaconda.org/conda-forge/sphinx-versioned-docs/
    :alt: Conda - Version

.. |pypi-downloads| image:: https://img.shields.io/pypi/dm/sphinx-versioned-docs
   :target: https://pypi.org/project/sphinx-versioned-docs/
   :alt: PyPI - Downloads

.. |conda-downloads| image:: https://anaconda.org/conda-forge/sphinx-versioned-docs/badges/downloads.svg
   :target: https://anaconda.org/conda-forge/sphinx-versioned-docs/
   :alt: Anaconda - Downloads

.. _theme gallery: https://devanshshukla99.github.io/sphinx-versioned-docs/main/theme-gallery/
.. _documentation: https://sphinx-versioned-docs.readthedocs.io/en/latest/
