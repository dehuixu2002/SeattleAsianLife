import json

import pytest

from SeattleAsianLife.guide_export import export_preview


def test_export_preview_smoke(tmp_path):
    """
    author: xinyz62
    reviewer: dehuixu2002
    category: smoke test
    """
    # In smoke test, we check  export_preview can create an HTML file.
    path = tmp_path / "guide.html"
    shops = [{"name": "Test Cafe"}]
    export_preview(path, places=shops)
    assert path.is_file()


def test_export_preview_one_shot(tmp_path):
    """
    author: xinyz62
    reviewer: dehuixu2002
    category: one-shot test
    """
    # In one shot test, we imagine a place
    # We check that the page contains the test shop's name and coordinates.
    path = tmp_path / "guide.html"
    shops = [{"name": "Test Cafe", "latitude": 10, "longitude": -10}]
    export_preview(path, places=shops)
    html = path.read_text(encoding="utf-8")
    line = html.split("const places = ", 1)[1].splitlines()[0]
    saved = json.loads(line.removesuffix(";"))  # Parse JSON instead of matching text.
    assert saved == shops  # Compare the full shop record.


def test_export_preview_edge_missing_folder(tmp_path):
    """
    author: xinyz62
    reviewer: dehuixu2002
    category: edge test
    """
    # HW3 revision: check the error when the output folder does not exist.
    path = tmp_path / "missing" / "guide.html"
    with pytest.raises(FileNotFoundError) as error:
        export_preview(path, places=[{"name": "Test Cafe"}])
    assert error.value.filename == str(path)


def test_export_preview_edge(tmp_path):
    """
    author: xinyz62
    reviewer: dehuixu2002
    category: edge test
    """
    # In edge test, we check that the page can be created with no shops.
    path = tmp_path / "guide.html"
    export_preview(path, places=[])
    html = path.read_text(encoding="utf-8")
    assert "const places = [];" in html


@pytest.mark.parametrize("n", [1, 2, 3])  # Run each count separately.
def test_export_preview_pattern(tmp_path, n):
    """
    author: xinyz62
    reviewer: dehuixu2002
    category: pattern test
    """
    # In pattern test, we check that the page contains the same number of shops as the input.
    path = tmp_path / "guide.html"
    shops = [{"name": "Cafe A"}, {"name": "Cafe B"}, {"name": "Cafe C"}]
    export_preview(path, places=shops[:n])
    html = path.read_text(encoding="utf-8")
    line = html.split("const places = ", 1)[1].splitlines()[0]
    saved = json.loads(line.removesuffix(";"))
    assert len(saved) == n
