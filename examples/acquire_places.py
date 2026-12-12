"""Acquire a shared BBBike PBF explicitly, then publish a Seattle-only place dataset."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from SeattleAsianLife.models import DataLoadError
from SeattleAsianLife.osm_places import DEFAULT_PBF, ensure_pbf, extract_places
from SeattleAsianLife.place_classification import validate_curation_entry
from SeattleAsianLife.place_pipeline import process_candidates
from SeattleAsianLife.place_snapshots import publish_places, sha256_file


def acquire_places(
    pbf: Path,
    output_dir: Path,
    *,
    download: bool = False,
    expected_sha256: str | None = None,
    curation: Path | None = None,
) -> dict:
    """Run an explicit refresh; ordinary readers never download or parse the PBF."""
    source = ensure_pbf(pbf, download=download, expected_sha256=expected_sha256)
    rules = {}
    if curation:
        try:
            rules = json.loads(curation.read_text(encoding="utf-8"))
            if not isinstance(rules, dict):
                raise ValueError("Curation must map OSM source IDs to cited decisions")
            for source_id, entry in rules.items():
                validate_curation_entry(source_id, entry)
        except (OSError, ValueError) as exc:
            raise DataLoadError(f"Cannot read place curation: {exc}") from exc
    candidates, boundary, header = extract_places(pbf)
    # Detect concurrent source replacement rather than publishing mixed provenance.
    if sha256_file(pbf) != source["sha256"]:
        raise DataLoadError("PBF changed during extraction")
    clean, review, findings, audit = process_candidates(candidates, boundary, curated=rules)
    boundary_digest = hashlib.sha256(json.dumps(boundary, sort_keys=True).encode()).hexdigest()
    config = {
        "extractor": "osmium nodes/ways/assembled areas",
        "scope": "Seattle admin_level=8",
        "boundary_sha256": boundary_digest,
        "boundary_source": boundary["features"][0]["properties"],
        "curation_sha256": sha256_file(curation) if curation else None,
        "curation": rules,
        "price_policy": "unknown; never inferred from categories or OSM cost tags",
        "dependency_versions": {name: version(name) for name in ("osmium", "shapely", "pandas")},
    }
    report = {
        **findings,
        "source": "OpenStreetMap",
        "source_snapshot": {**source, **header},
        "retrieved_at": source.get("retrieved_at"),
        "extracted_at": datetime.now(timezone.utc).isoformat(),
        "configuration": config,
        "license": "ODbL-1.0",
        "attribution": "© OpenStreetMap contributors",
    }
    return publish_places(output_dir, clean, review, report, candidates=audit)


def main() -> None:
    """Refresh production data locally with optional, explicit network acquisition."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pbf", type=Path, default=DEFAULT_PBF)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--expected-sha256")
    parser.add_argument(
        "--curation", type=Path,
        default=Path(__file__).with_name("curation") / "seattle_places.json",
    )
    parser.add_argument("--output-dir", type=Path, default=Path("data/processed/places"))
    args = parser.parse_args()
    try:
        manifest = acquire_places(
            args.pbf,
            args.output_dir,
            download=args.download,
            expected_sha256=args.expected_sha256,
            curation=args.curation,
        )
    except DataLoadError as exc:
        parser.exit(1, str(exc) + "\n")
    print(
        json.dumps(
            {
                key: value
                for key, value in manifest.items()
                if key not in {"artifacts", "source_snapshot"}
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
