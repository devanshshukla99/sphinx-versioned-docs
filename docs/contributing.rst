.. _contributing:

=================
How to contribute
=================

Welcome contributors!

Installation
============

In order to contribute to this project you'll need to install the package via source with all dependencies. Follow :ref:`dev build <dev-version>` for more info.

.. code:: console

   $ python -m pip install -e .[all]

Build and upload a new version of sphinx-versioned-docs
=======================================================

Generate package to distribute
------------------------------

This builds your python project and creates the `dist` directory (among other things).

.. code:: console

   $ python -m pip install build
   $ python -m build

Publish to PyPI
---------------

Publish a GitHub release for the version tag to trigger the
`PyPI Release workflow <https://github.com/devanshshukla99/sphinx-versioned-docs/actions/workflows/release.yml>`__.
The workflow builds the distributions, checks them with Twine, and publishes them to PyPI.

You can also run the workflow manually from GitHub Actions. Select a tag to publish to PyPI.
