"""Build the English and Japanese WI-5000 guides from MyST Markdown."""

from pathlib import Path

project = "wi5000"
extensions = ["sphinx.ext.napoleon", "autoapi.extension", "myst_parser"]
html_theme = "sphinx_rtd_theme"
html_theme_options = {"collapse_navigation": False, "navigation_depth": 3}
html_show_sourcelink = False


# 機器や GUI を起動せずに、公開クラスと関数をソースから抽出する。
autoapi_dirs = [str(Path(__file__).resolve().parents[1] / "src" / "wi5000")]
autoapi_add_toctree_entry = False
autoapi_options = ["members", "undoc-members", "show-inheritance"]
autoapi_ignore = ["*/install-pyi.py", "*/scripts/*", "*/templates/*"]
