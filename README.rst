=====================
sphinx-versioned-docs
=====================

|build| |python-versions| |license|

|pypi-version| |pypi-downloads| |conda-version| |conda-downloads|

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

If your Sphinx configuration is at ``docs/conf.py``, run this command from the root of your Git repository:

.. code-block:: bash

   sphinx-versioned

By default, each version has its own directory under ``docs/_build``. For example, the home page for the ``main`` branch is ``docs/_build/main/index.html``.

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
.. _documentation: https://devanshshukla99.github.io/sphinx-versioned-docs/
