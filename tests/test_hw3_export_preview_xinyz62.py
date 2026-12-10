import json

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
    assert '"name": "Test Cafe"' in html
    assert '"latitude": 10,' in html
    assert '"longitude": -10}' in html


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


def test_export_preview_pattern(tmp_path):
    """
    author: xinyz62
    reviewer: dehuixu2002
    category: pattern test
    """
    # In pattern test, we check that the page contains the same number of shops as the input.
    path = tmp_path / "guide.html"
    shops = [{"name": "Cafe A"}, {"name": "Cafe B"}, {"name": "Cafe C"}]
    for n in [1, 2, 3]:
        export_preview(path, places=shops[:n])
        html = path.read_text(encoding="utf-8")
        line = html.split("const places = ", 1)[1].splitlines()[0]
        saved = json.loads(line.removesuffix(";"))
        assert len(saved) == n
