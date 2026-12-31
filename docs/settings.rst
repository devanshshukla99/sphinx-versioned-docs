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

These command line options must be specified when executing the ``sphinx-versioned`` command.

.. option:: -c <directory>, --chdir <directory>

    Change the current working directory.

.. option:: --git-root <directory>

    Path to the git-root of the current repo. Default is the current working directory.

.. option:: -o <directory>, --output <directory>

    Set the output directory.

.. option:: --local-conf <directory>

    Path to the ``conf.py`` for ``sphinx-versioned``. Default is ``conf.py`` at the current working directory.

.. option:: --reset-intersphinx

    Resets intersphinx mapping; acts as a patch for issue `#17 <https://github.com/devanshshukla99/sphinx-versioned-docs/issues/17>`__. Default is `False`.

.. option:: --sphinx-compability

    Adds compatibility for older sphinx versions by monkey patching certain functions. Default is `False`.

.. option:: --prebuild, --no-prebuild

    Pre-build all versions to make sure ``sphinx-build`` has no issues and pass-on the successful builds to ``sphinx-versioned-docs``. Default is `True`.

.. option:: -b <branch names>, --branch <branch names>

    Select branches and tags by name or shell-style pattern. Separate patterns with
    commas, spaces or ``|``. Prefix a pattern with ``-`` to exclude matching versions.
    Exclusions apply last. With only exclusions, the builder starts with all branches and tags.

    Example: ``sphinx-versioned --branch="main, v1.0, v2.0"``

    ``sphinx-versioned --branch="main, -v*"``

.. option:: -m <branch name>, --main-branch <branch name>

    Specify the main-branch to which the top-level ``index.html`` redirects to. Default is ``main``.

.. option:: --floating-badge, --badge

    Turns the version selector menu into a floating badge. Default is `False`.

.. option:: --quite, --no-quite

    Silents the output from `sphinx`. Use `--no-quite` to get complete-output from `sphinx`. Default is `True`.

.. option:: -v, --verbose

    Pass ``-vv`` directly to Sphinx for verbose output. Default is `False`.

.. option:: -log <level>, --log <level>

    Set the logging level to ``debug``, ``info`` (default), ``warning``, ``error``, or ``critical``.

.. option:: --force

    Force branch selection. Use this option to build detached head/commits. Default is `False`.

.. option:: --help

    Show the help message in command-line.
