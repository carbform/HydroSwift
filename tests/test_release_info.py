"""Version, citation and accepted file formats stay consistent."""

import re
from pathlib import Path

import pandas as pd
import pytest

import hydroswift
from hydroswift.core import engine

ROOT = Path(__file__).resolve().parents[1]


def test_one_version_everywhere():
    pyproject = re.search(r'^version = "(.+)"', (ROOT / "pyproject.toml").read_text(), re.M).group(1)
    cff = re.search(r"^version: (.+)$", (ROOT / "citation.cff").read_text(), re.M).group(1).strip()
    from hydroswift.gui import __version__ as gui_version
    assert hydroswift.__version__ == pyproject == cff == gui_version


def test_version_has_a_changelog_entry():
    assert f"## {hydroswift.__version__} " in (ROOT / "changelog.md").read_text()


def test_cite_matches_citation_file(capsys):
    hydroswift.cite()
    text = capsys.readouterr().out
    cff = (ROOT / "citation.cff").read_text()
    repo = re.search(r"^repository-code: (.+)$", cff, re.M).group(1).strip()
    assert repo in text and hydroswift.__version__ in text
    assert "Journal" not in text  # the paper is not published yet


def test_gui_launch_turns_off_usage_statistics(monkeypatch):
    from hydroswift.gui import app
    import streamlit.web.cli as stcli
    seen = {}
    monkeypatch.setattr(stcli, "main", lambda: seen.setdefault("argv", list(__import__("sys").argv)))
    with pytest.raises(SystemExit):
        app.run_web()
    assert "--browser.gatherUsageStats=false" in seen["argv"]
    assert "--server.address=localhost" in seen["argv"]


@pytest.mark.parametrize("fmt", ["parquet", "gpkg", "CSV"])
def test_fetch_refuses_formats_it_cannot_write(tmp_path, fmt):
    table = pd.DataFrame([{"Source": "WRIS", "ID": "X", "Title": "t"}])
    with pytest.raises(ValueError, match="merge"):
        engine.fetch_catalog(table, output_dir=tmp_path, format=fmt)
    assert not any(tmp_path.iterdir())
