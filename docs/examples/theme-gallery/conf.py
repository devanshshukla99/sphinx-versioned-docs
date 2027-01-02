from git import Repo

project = "Sphinx Theme Gallery"
with Repo("..") as repo:
    html_theme = repo.active_branch.name

html_title = f"{project} - {html_theme}"

if html_theme == "sphinx_immaterial":
    # Initialize the theme before Sphinx creates its domains and skip font downloads.
    extensions = [html_theme]
    html_theme_options = {"font": False}
