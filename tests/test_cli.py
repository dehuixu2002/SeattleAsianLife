"""CLI tests for dataset validation, coverage reporting, and MCP delegation."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from SeattleAsianLife.cli import build_snapshot_settings, run_cli
from SeattleAsianLife.place_snapshots import sha256_file

FIXTURES = Path(__file__).parent / "fixtures"


def _make_manifest(tmp_path: Path) -> Path:
    places_csv = tmp_path / "places.csv"
    review_csv = tmp_path / "review.csv"
    meta_json = tmp_path / "meta.json"
    shutil.copy2(FIXTURES / "sample_places_clean.csv", places_csv)
    review_csv.write_text("name,category\n", encoding="utf-8")
    meta_json.write_text("{}", encoding="utf-8")
    manifest = {
        "file": "places.csv",
        "sha256": sha256_file(places_csv),
        "retrieved_at": "2026-12-10T00:00:00Z",
        "artifacts": {
            "clean": {"file": "places.csv", "sha256": sha256_file(places_csv)},
            "review": {"file": "review.csv", "sha256": sha256_file(review_csv)},
            "metadata": {"file": "meta.json", "sha256": sha256_file(meta_json)},
        },
    }
    manifest_path = tmp_path / "places.manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return manifest_path


def test_cli_validate_and_coverage_commands(tmp_path: Path, capsys, monkeypatch) -> None:
    manifest = _make_manifest(tmp_path)
    facilities = FIXTURES / "sample_facilities.csv"
    inspections = FIXTURES / "sample_inspections_clean.csv"
    matches = FIXTURES / "sample_matches.csv"

    settings = build_snapshot_settings(
        places_manifest=str(manifest),
        facilities_csv=str(facilities),
        inspections_csv=str(inspections),
        matches_csv=str(matches),
    )
    assert settings["SEATTLEASIANLIFE_PLACES_MANIFEST"] == str(manifest)

    assert run_cli(["--places-manifest", str(manifest), "validate", "--require-ready"]) == 1
    partial = json.loads(capsys.readouterr().out)
    assert not partial["ready"]
    assert "inspections" in partial["missing"]
    code_val = run_cli(
        [
            "--places-manifest",
            str(manifest),
            "--facilities-csv",
            str(facilities),
            "--inspections-csv",
            str(inspections),
            "--matches-csv",
            str(matches),
            "validate",
        ]
    )
    assert code_val == 0
    val_out = json.loads(capsys.readouterr().out)
    assert val_out["status"] == "valid"
    assert val_out["places_loaded"] > 0

    code_cov = run_cli(
        [
            "--places-manifest",
            str(manifest),
            "--facilities-csv",
            str(facilities),
            "--inspections-csv",
            str(inspections),
            "--matches-csv",
            str(matches),
            "coverage",
        ]
    )
    assert code_cov == 0
    cov_out = json.loads(capsys.readouterr().out)
    assert "places_with_address" in cov_out
    assert "categories" in cov_out

    # Invalid manifest path cleanly sets place source status to error -> exit 1.
    code_bad = run_cli(["--places-manifest", str(tmp_path / "missing.manifest.json"), "validate"])
    assert code_bad == 1

    called: list[bool] = []
    monkeypatch.setattr(
        "SeattleAsianLife.cli.SeattleAsianLifeMcpServer.serve_stdio",
        lambda _self: called.append(True),
    )
    assert run_cli(["--places-manifest", str(manifest), "mcp"]) == 0
    assert called == [True]


def test_default_cli_uses_live_report_and_explicit_paths_override(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for key in (
        "LIVE_BUNDLE",
        "FACILITIES_CSV",
        "MATCHES_CSV",
        "INSPECTIONS_CSV",
        "PLACES_MANIFEST",
    ):
        monkeypatch.delenv("SEATTLEASIANLIFE_" + key, raising=False)
    bundle = tmp_path / "data/processed/live"
    bundle.mkdir(parents=True)
    (bundle / "report.json").write_text("{}")
    key = "SEATTLEASIANLIFE_LIVE_BUNDLE"
    assert build_snapshot_settings()[key] == "data/processed/live"
    monkeypatch.setenv(key, "other")
    assert build_snapshot_settings()[key] == "other"
    assert key not in build_snapshot_settings(places_manifest="explicit.json")


def test_maybe_load_openrouter_env_reads_encrypted_file_safely(tmp_path, monkeypatch):
    from SeattleAsianLife import credentials
    from SeattleAsianLife.cli import _maybe_load_openrouter_env

    env_file = tmp_path / ".env"
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert not _maybe_load_openrouter_env(env_file)

    env_file.write_text("SAL_OPENROUTER_ENCRYPTED=dummy\n", encoding="utf-8")
    monkeypatch.setattr(credentials, "load_key", lambda _path: "sk-or-v1-" + "a" * 32)
    assert _maybe_load_openrouter_env(env_file)
    assert "sk-or-v1-" in __import__("os").environ["OPENROUTER_API_KEY"]
