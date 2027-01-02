2.0 (2027-01-02)
=================================

This release modernizes the project's build infrastructure, CLI, and version selector.
It introduces native theme integrations, safer checkout and build operations, and updated Python and Sphinx requirements.

Due to backwards incompatible changes, users upgrading from 1.x should review the changes listed below.

Backwards Incompatible Changes
------------------------------

- The project now supports Python 3.11 through 3.14. (`#84 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/84>`__)
- Sphinx 9.0.4 or later and Typer 0.25.1 or later are required. (`#87 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/87>`__)
- **CLI changes**

  The following command-line options have been renamed or removed.
  Update existing commands and CI configurations accordingly.

  =================================  ============================
  Previous option                    Replacement
  =================================  ============================
  ``-O``                             ``-o`` or ``--output``
  ``-rI``                            ``--reset-intersphinx``
  ``-Sc``                            ``--sphinx-compatibility``
  ``--quite``, ``--no-quite``         ``--quiet``, ``--no-quiet``
  ``--log``, ``-log``                 ``--log-level``
  =================================  ============================

  The ``--verbose`` option now takes precedence over ``--quiet``.

  Python callers must rename the ``quite`` configuration key to ``quiet``. (`#91 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/91>`__)


Features
--------

- The JavaScript-based version selector has been replaced with a native HTML menu. (`#93 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/93>`__)
- The version selector now integrates with PyData Sphinx Theme, Sphinx Book Theme, Furo, Alabaster, Shibuya, Sphinx Immaterial and Sphinx Awesome.
  Other themes without a dedicated integration use a floating badge. (`#93 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/93>`__)
- Use ``-W`` or ``--fail-on-warning`` to treat Sphinx warnings as errors and stop the build if a prebuild or final build fails.
  By default, warnings remain non-fatal. (`#95 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/95>`__)


Bug Fixes
---------

- Fixed the versions selector menu missing from all pages when building with Sphinx 9.0 or later. (`#83 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/83>`__)
- Builds now resolve relative repository, config, and output paths against ``--chdir`` and run Sphinx from that directory.

  Builds restore the original branch or detached HEAD after checkout failures and protect ignored files during checkouts. (`#89 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/89>`__)
- The version selector now links to the correct version from nested pages, even when branch or tag names contain slashes or special characters such as ``feature/#123``. (`#90 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/90>`__)


Added/Improved Documentation
----------------------------

- Add an automatically generated theme gallery demonstrating versioned documentation across supported Sphinx themes. (`#92 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/92>`__)


Trivial/Internal Changes
------------------------

- CI now runs pre-commit hooks for linting, formatting, type checking, and spelling. (`#86 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/86>`__)


1.4 (2024-08-17)
================

Deprecations and Removals
-------------------------

- The theme specific versions selector menu/badge is deprecated in favour of consistent experience
  across themes. Now, every theme will have the selector menu either in its sidebar or in its
  footer(if the theme supports it). (`#47 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/47>`__)
- The CLI option ``--branches`` is removed in favour of ``--branch`` and ``-b``. (`#67 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/67>`__)


Features
--------

- Added a feature to either have the vanilla versions selector menu or have it as a floating badge via
  using either ``--floating-badge`` or ``--badge`` option available through command-line. (`#47 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/47>`__)
- Modified the ``--branch``/ ``-b`` to accommodate branch selection/exclusion. Now, any branch can be selected
  by mentioning it in ``--branch``/``--b`` and any can be excluded by adding a ``-`` in front of the branch/tag
  name in the cli argument.
  Like ``--branch main,-v1.0,v2.0`` will select ``main``, ``v2.0`` and will exclude ``v1.0``. (`#69 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/69>`__)
- Adds windows compatibility. (`#76 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/76>`__)
- Added regex support for selecting and excluding branches and tags.
  Now, any branch can be selected by mentioning it in ``--branch``/ ``--b`` and any can be excluded by adding a ``-``
  in front of the branch/tag name in the argument.

  Suppose there are 3 branches and tags: ``main, v1.0, v2.0``.
  The argument ``--branch main,-v*`` will select ``main`` and will exclude ``v1.0`` and ``v2.0``.
  Similarly, the argument ``--branch -main,v*`` will select ``v1.0`` and ``v2.0`` and will exclude ``main``.

  Note: selecting a branch takes precedence over excluding one. (`#80 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/80>`__)


1.3.2 (2024-03-08)
==================

Bug Fixes
---------

- Fixed `branch not found` bug when selecting branches using `-b` in CLI.


1.3.1 (2024-02-28)
==================

Bug Fixes
---------

- Fixed conda-forge builds by setting ``git_python_refresh`` environ to ``quite``. (`#62 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/62>`__)


1.3 (2024-02-28)
================

Features
--------

- Adds the capability to build detached heads if either the head is already detached or that particular commit is
  specified via `--branches` arg, provided that `--force` is supplied. Additionally, if the main-branch is not
  specified via `--main-branch` then the currently checkout out branch/tag will be considered as the main branch
  for generating the top-level `index.html`. (`#45 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/45>`__)
- Added a searchbar and project url field for `sphinx-rtd-theme` and `bootstrap-astropy`. The project url can
  be set using `sv_project_url` option in `conf.py`. (`#48 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/48>`__)


Bug Fixes
---------

- Fixed a bug in flyout's eventlistener where it erroneously used to trigger on the outer flyout element. (`#48 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/48>`__)
- Fixed a bug where the versions selector menu shows a scoll-bar in `sphinx-rtd-theme`. (`#55 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/55>`__)
- Fixed a bug in which the static assets were being copied to the same location multiple times. (`#60 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/60>`__)


Added/Improved Documentation
----------------------------

- Added documentation strings. (`#39 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/39>`__)
- Added a sample github-action to showcase the process of building and deploying versioned docs to github-pages/other-locations. (`#46 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/46>`__)
- Improved package-wide documentation. Added doc-strings and improved tutorial and installation instructions for fresh users. (`#53 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/53>`__)


1.2 (2024-02-01)
================

Deprecations and Removals
-------------------------

- Removed ``--list-branches`` and ``-l`` arg in cli-app. (`#39 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/39>`__)


Features
--------

- Added `sphinx_compatibility` kwarg to help generate documentations for versions using deprecated function.
  Currently, monkey patching `app.add_stylesheet` -> `app.add_css_file`. (`#33 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/33>`__)
- Generates a top-level index page which redirect to the index page of the main branch.
  By default, the main branch is "main" / can be changed using the `--main-branch` kwarg. (`#34 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/34>`__)


Bug Fixes
---------

- Hotfix for #17. It solves by resetting the intersphinx mapping var for the next execution. Forces ``--no-prebuild``. (`#25 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/25>`__)
- Fixed version menu flyout script in `sphinx_rtd_theme`. Not entirely sure why but somehow `sphinx_rtd_theme` doesn't require the flyout script anymore. (`#27 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/27>`__)
- Fixed a bug where versions menu was working from the top-level however, it used fail when accessing other versions from deep links. (`#37 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/37>`__)


1.1 (2023-05-19)
================

Backwards Incompatible Changes
------------------------------

- Migrating call command from ``sphinx-versioned build`` to just ``sphinx-versioned`` for simplicity. (`#21 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/21>`__)


Features
--------

- Added ``--list-branches`` and ``-l`` arg in cli-app. (`#22 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/22>`__)


1.0 (2023-05-03)
================

Backwards Incompatible Changes
------------------------------

- Breaking previously forked functionality of ``sphinx-versions``. (`#5 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/5>`__)
- The package will now be called via ``sphinx-versioned``. (`#6 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/6>`__)
- Removed windows from the list of compatible platforms due to an issue with ``pwd``, which is probably a dependency of ``gitpython``. (`#15 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/15>`__)


Features
--------

- Added support for ``sphinx-astropy`` theme. (`#10 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/10>`__)
- Pre-building all tags and branches to list only successful builds in the versions menu. It will double the build time; however, it can be avoided by disabling the pre-building using ``--no-prebuild`` arg or by specifically selecting the tag/branch names via ``--branches`` argument, note that it takes a ``str`` argument of the form "main, master". (`#12 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/12>`__)


Bug Fixes
---------

- Fixed click 8+ compatibility and ``add_css_file``. (`#1 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/1>`__)
- Fixed version menu loading issue with ``sphinx_rtd_theme``. (`#11 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/11>`__)


Added/Improved Documentation
----------------------------

- Updated documentation with respect to new functionalities. (`#6 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/6>`__)
- Updated documentation, added ``docs/install.rst``, ``docs/api.rst`` and more. (`#16 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/16>`__)


Trivial/Internal Changes
------------------------

- Added workflows to maintain and verify codestyle using ``black``. (`#2 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/2>`__)
- Added CI infrastructure to test the package against an empty package created using sphinx-quickstart. (`#4 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/4>`__)
- Added tests to verify the package against ``sphinx_rtd_theme``, ``astropy_sphinx_theme`` and ``alabaster`` themes. (`#13 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/13>`__)
- Migrating to ``towncrier`` for changelog management. (`#19 <https://github.com/devanshshukla99/sphinx-versioned-docs/pull/19>`__)
