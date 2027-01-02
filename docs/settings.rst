.. _settings:

========
Settings
========

.. code-block:: console

    $ sphinx-versioned [OPTIONS]

The ``sphinx-versioned-docs`` reads options from two sources:

    * From the sphinx ``conf.py`` file.
    * From the provided command-line-arguments.

Configuration File Arguments
============================

Currently, only the ``sv_project_url`` can be set via the ``conf.py``. More options coming in future releases.

.. option:: sv_project_url: <url>

    Setting this variable will make sure that the ``Project home`` is listed on the versions selector badge/menu.

Command Line Arguments
======================

Relative paths for ``--git-root``, ``--output``, and ``--local-conf`` are relative to ``--chdir`` or the current working directory.

.. option:: -c <directory>, --chdir <directory>

    Change the current working directory.

.. option:: --git-root <directory>

    Path to the git-root of the current repo. Default is the current working directory.

.. option:: -o <directory>, --output <directory>

    Set the output directory.

.. option:: --local-conf <directory>

    Path to the Sphinx configuration file or its directory. Defaults to ``docs/conf.py``.

.. option:: --reset-intersphinx

    Resets intersphinx mappings and disables prebuild. This acts as a patch for issue `#17 <https://github.com/devanshshukla99/sphinx-versioned-docs/issues/17>`__. Default is `False`.

.. option:: --sphinx-compatibility

    Support legacy extensions that call ``app.add_stylesheet()``.

.. option:: --worktree, --checkout

    By default, each prebuild and final build runs in a temporary Git worktree with a detached HEAD.
    Both passes use the same commit for each version.
    Local edits, untracked files and ignored files from your checkout are absent.
    The builder publishes the HTML to the original output directory.

    Use ``sphinx-versioned --checkout`` to switch revisions in your working tree and restore the starting branch or commit afterwards.

    Python callers can select checkout mode with ``use_worktree=False`` in
    ``BuildConfig``. The default is ``True``.

.. option:: --prebuild, --no-prebuild

    Pre-build all versions to make sure ``sphinx-build`` has no issues and pass-on the successful builds to ``sphinx-versioned-docs``. Default is `True`.

.. option:: -b <branch names>, --branch <branch names>

    Select branches and tags by name or shell-style pattern. Separate patterns with
    commas, spaces or ``|``. Prefix a pattern with ``-`` to exclude matching versions.
    Exclusions apply last. With only exclusions, the builder starts with all branches and tags.

    Example: ``sphinx-versioned --branch="main, v1.0, v2.0"``

    ``sphinx-versioned --branch="main, -v*"``

.. option:: -m <branch name>, --main-branch <branch name>

    Choose the redirect target for the top-level ``index.html``. The default is ``main`` or, with ``--force``, the active branch.

.. option:: --floating-badge, --badge

    Forces the floating badge on all revisions. By default, the selector uses the
    layout of each :ref:`supported theme <themes>` and falls back to a badge for other themes.

.. option:: --quiet, --no-quiet

    Suppress Sphinx output by default. Use ``--no-quiet`` to show build output.

.. option:: -v, --verbose

    Pass ``-vv`` directly to Sphinx for verbose output. Overrides ``--quiet``.

.. option:: --log-level <level>

    Set the logging level to ``debug``, ``info`` (default), ``warning``, ``error``, or ``critical``.

.. option:: --force

    Force branch selection. Use this option to build detached head/commits. Default is `False`.

.. option:: --version

    Print the installed package version and exit.

.. option:: --help

    Show the help message in command-line.
