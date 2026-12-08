from SeattleAsianLife import guide_export
from SeattleAsianLife.models import INSPECTION_DISCLAIMER


def test_demo_inspection_conflict_is_withheld_in_both_row_orders(monkeypatch):
    read_sample = guide_export.read_sample
    inspections = read_sample("inspections.csv")
    inspections[1]["inspection_result"] = "Unsatisfactory"
    for rows in (inspections, list(reversed(inspections))):
        monkeypatch.setattr(
            guide_export, "read_sample",
            lambda name: rows if name == "inspections.csv" else read_sample(name),
        )
        place = next(
            place for place in guide_export.load_places()
            if place["name"].startswith("synthetic: u-district noodle house")
            or "noodle house" in place["name"].lower()
        )
        outcome, = [record for record in place["inspections"] if record["conflicting"]]
        assert outcome["result"] is None
        assert outcome["sources"] == ["Public Health - Seattle & King County"]


def test_guide_labels_demo_and_published_snapshot(tmp_path):
    output = tmp_path / "guide.html"
    guide_export.export_preview(output)
    demo = output.read_text(encoding="utf-8")
    assert "Demonstration data" in demo
    assert INSPECTION_DISCLAIMER in demo

    guide_export.export_preview(output, places=[], manifest={"version": "example-v1"})
    published = output.read_text(encoding="utf-8")
    assert "Published place snapshot" in published
    assert "example-v1" in published
    assert "Demonstration data" not in published
