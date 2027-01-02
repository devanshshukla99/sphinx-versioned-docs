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

.. option:: --prebuild, --no-prebuild

    Prebuild each selected version and skip failed versions unless :option:`-W` is set.
    Prebuilds are enabled by default.

.. option:: -b <branch names>, --branch <branch names>

    Select local branches and tags by name or shell-style pattern. Separate patterns with
    commas, spaces or ``|``. Prefix a pattern with ``-`` to exclude matching versions.
    Exclusions apply last. With only exclusions, the builder starts with all local branches and tags.

    The builder pins commits before prebuilding.
    It checks out local branches by name and stops if a branch has moved; other versions build on a detached HEAD.

    ``sphinx-versioned --branch="main, v1.0, v2.0"`` builds three named versions.

    ``sphinx-versioned --branch="-v*"`` excludes all names starting with ``v``.

.. option:: -m <branch name>, --main-branch <branch name>

    Choose the redirect target for the top-level ``index.html``. The default is ``main`` or, with ``--force``, the active branch.

.. option:: --floating-badge, --badge

    Forces the floating badge on all revisions. By default, the selector uses the
    layout of each :ref:`supported theme <themes>` and falls back to a badge for other themes.

.. option:: -W, --fail-on-warning

    Treat Sphinx warnings as errors and abort the build if a prebuild or final build fails.
    By default, warnings are non-fatal.

.. option:: --quiet, --no-quiet

    Suppress Sphinx output by default. Use ``--no-quiet`` to show build output.

.. option:: -v, --verbose

    Pass ``-vv`` directly to Sphinx for verbose output. Overrides ``--quiet``.

.. option:: --log-level <level>

    Set the logging level to ``debug``, ``info`` (default), ``warning``, ``error``, or ``critical``.

.. option:: --force

    Allow arbitrary Git revisions and include the current detached HEAD in version discovery.
    If Git cannot resolve a name, the builder looks for a fetched remote-tracking branch.
    For example, ``sphinx-versioned --force --branch main,master`` can build local ``main``
    and ``origin/master`` as ``master`` without creating a local branch.

    If multiple remotes match, set Git's ``checkout.defaultRemote`` or specify
    the remote explicitly with ``--force --branch origin/master``.

.. option:: --version

    Print the installed package version and exit.

.. option:: --help

    Show the help message in command-line.
