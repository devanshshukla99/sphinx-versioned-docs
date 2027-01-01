from git import Repo

project = "Sphinx Theme Gallery"
with Repo("..") as repo:
    html_theme = repo.active_branch.name

html_title = f"{project} - {html_theme}"
