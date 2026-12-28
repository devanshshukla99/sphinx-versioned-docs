The Python API now uses ``GitVersions(git_root, force_branches)`` and ``BuiltVersions(versions)``.
Remove the ``build_directory`` argument from both calls.
Use ``BuiltVersions(git_versions.all_versions)`` to access branch and tag links.
``VersionedDocs`` now creates the output directory.
