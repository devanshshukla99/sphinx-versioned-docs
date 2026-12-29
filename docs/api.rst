=================
API documentation
=================

Entry application
-----------------

Both ``sphinx-versioned`` and ``python -m sphinx_versioned`` run the Typer app
defined in :mod:`sphinx_versioned.cli`.

.. automodule:: sphinx_versioned.cli
    :members:
    :private-members:
    :show-inheritance:


Building workflow
-----------------

.. automodule:: sphinx_versioned.build
    :members:
    :private-members:
    :show-inheritance:

Sphinx extension
----------------

The sphinx-extension is added by default on running ``sphinx-versioned`` to inject the versions flyout
menu directly to the html files.

.. automodule:: sphinx_versioned.sphinx_
    :members:
    :private-members:
    :show-inheritance:

-------------------------------------------

Utiliies/ Libraries
-------------------

.. automodule:: sphinx_versioned.versions
    :members:
    :private-members:
    :show-inheritance:

.. automodule:: sphinx_versioned.lib
    :members:
    :private-members:
    :show-inheritance:
