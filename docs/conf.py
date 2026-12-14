"""Build the English and Japanese WI-5000 guides from MyST Markdown."""

project = "wi5000"
extensions = ["myst_parser"]
html_theme = "sphinx_rtd_theme"
html_theme_options = {"collapse_navigation": False, "navigation_depth": 3}
html_show_sourcelink = False
