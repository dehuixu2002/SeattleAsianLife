"""Integrity-checked local place snapshots and atomic dataset publication."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import pandas as pd

from .models import PLACES_COLUMNS, PLACES_DTYPES, DataLoadError
from .transportation_data import resolve_manifest_snapshot


def sha256_file(path: str | Path) -> str:
    """Hash a local file in bounded memory, including large reusable OSM extracts."""
    digest = hashlib.sha256()
    try:
        with Path(path).open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
    except OSError as exc:
        raise DataLoadError(f"Cannot hash {path}: {exc}") from exc
    return digest.hexdigest()


def _validate_provenance(value: dict) -> dict:
    if not isinstance(value, dict):
        raise ValueError("Manifest must be an object")
    if "source_snapshot" in value and not isinstance(value["source_snapshot"], dict):
        raise ValueError("source_snapshot must be an object")
    for source in (value, value.get("source_snapshot", {})):
        for field in ("retrieved_at", "snapshot_timestamp"):
            if source.get(field) is not None:
                parsed = datetime.fromisoformat(source[field].replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    raise ValueError(f"{field} must include a timezone")
    return value


def read_manifest(path: Path) -> dict:
    """Read a manifest object with explicit load and provenance errors."""
    try:
        return _validate_provenance(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, UnicodeError, ValueError, TypeError, AttributeError) as exc:
        raise DataLoadError(f"Cannot read manifest {path}: {exc}") from exc


def _verify_artifacts(path: Path, manifest: dict) -> None:
    artifacts = manifest.get("artifacts", {})
    if not isinstance(artifacts, dict):
        raise DataLoadError("Invalid dataset artifacts")
    for name, artifact in artifacts.items():
        try:
            resolve_manifest_snapshot_for_artifact(path, artifact)
        except (TypeError, AttributeError) as exc:
            raise DataLoadError("Invalid dataset artifact manifest") from exc
        if name == "clean" and (
            artifact["file"] != manifest.get("file") or artifact["sha256"] != manifest.get("sha256")
        ):
            raise DataLoadError("Dataset clean artifact disagrees with top-level file or sha256")


def resolve_manifest_snapshot_for_artifact(path: Path, artifact: dict) -> Path:
    """Verify a manifest-relative file without accepting directory traversal."""
    if not isinstance(artifact, dict) or not isinstance(artifact.get("file"), str):
        raise DataLoadError("Invalid artifact file reference")
    resolved = (path.parent / artifact["file"]).resolve()
    if resolved.parent != path.parent.resolve():
        raise DataLoadError("Artifact must be in the manifest directory")
    if not isinstance(artifact.get("sha256"), str) or sha256_file(resolved) != artifact["sha256"]:
        raise DataLoadError(f"Checksum mismatch for {resolved}")
    return resolved


def resolve_place_source(source: Path) -> tuple[Path, dict]:
    """Verify an explicit manifest or adjacent metadata before loading any rows."""
    if source.name.endswith(".manifest.json"):
        # Reuse the public transportation resolver and its flat-file convention.
        try:
            path, manifest = resolve_manifest_snapshot(source)
            _validate_provenance(manifest)
        except (OSError, TypeError, ValueError, AttributeError) as exc:
            raise DataLoadError(f"Cannot resolve place snapshot: {exc}") from exc
        _verify_artifacts(source, manifest)
        return path, manifest
    for sidecar in (source.with_suffix(".metadata.json"), source.with_suffix(".manifest.json")):
        if sidecar.is_file():
            manifest = read_manifest(sidecar)
            if sha256_file(source) != manifest.get("sha256"):
                raise DataLoadError(f"Checksum mismatch for {source}")
            if "artifacts" in manifest:
                if manifest.get("file") != source.name:
                    raise DataLoadError("Dataset clean file disagrees with the requested source")
                _verify_artifacts(sidecar, manifest)
            if not manifest.get("retrieved_at"):
                times = [
                    item["retrieved_at"]
                    for item in manifest.get("requests", [])
                    if isinstance(item, dict) and item.get("retrieved_at")
                ]
                if times:
                    manifest["retrieved_at"] = min(times)
            return source, manifest
    return source, {}


def publish_places(
    output_dir: str | Path,
    clean: pd.DataFrame,
    review: pd.DataFrame,
    metadata: dict,
    *,
    candidates: list[dict] | None = None,
) -> dict:
    """Publish immutable artifacts behind one atomic places.manifest.json replace.

    Readers resolve the manifest once. A failure at any write/replace leaves the
    preceding complete dataset readable. Old versions are retained for readers
    already holding an earlier manifest. Full power-loss durability and version
    garbage collection are outside this publisher's scope.
    """
    if clean.empty or tuple(clean.columns) != PLACES_COLUMNS:
        raise DataLoadError("Refusing to publish an empty or noncanonical place dataset")
    directory = Path(output_dir)
    version = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + "-" + uuid4().hex[:12]
    moved = []
    published = False
    try:
        directory.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=directory) as staging:
            stage = Path(staging)
            clean_file = stage / f"places_clean.{version}.csv"
            clean.to_csv(clean_file, index=False)
            review_file = stage / f"places_review.{version}.csv"
            review.to_csv(review_file, index=False)
            report_file = stage / f"places_metadata.{version}.json"
            report_file.write_text(
                json.dumps(metadata, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                encoding="utf-8",
            )
            artifacts = {"clean": clean_file, "review": review_file, "metadata": report_file}
            if candidates is not None:
                raw_file = stage / f"places_candidates.{version}.json"
                raw_file.write_text(
                    json.dumps(candidates, ensure_ascii=False, allow_nan=False) + "\n",
                    encoding="utf-8",
                )
                artifacts["candidates"] = raw_file
            references = {
                key: {"file": file.name, "sha256": sha256_file(file)}
                for key, file in artifacts.items()
            }
            manifest = {
                **metadata,
                "version": version,
                **references["clean"],
                "artifacts": references,
            }
            pointer = stage / "places.manifest.json"
            pointer.write_text(
                json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                encoding="utf-8",
            )
            for file in artifacts.values():
                target = directory / file.name
                file.replace(target)
                moved.append(target)
            pointer.replace(directory / pointer.name)
            published = True
        return manifest
    except (OSError, ValueError, TypeError) as exc:
        if published:
            raise DataLoadError(
                f"Place dataset was published but staging cleanup failed: {exc}"
            ) from exc
        for target in moved:
            try:
                target.unlink(missing_ok=True)
            except OSError:
                pass  # An unreferenced new file cannot change the old dataset.
        raise DataLoadError(f"Could not publish place dataset: {exc}") from exc


def load_place_snapshot(
    manifest_path: str | Path, *, allow_runtime: bool = False,
) -> tuple[pd.DataFrame, dict]:
    """Read a local manifest and its verified place snapshot.

    Args:
        manifest_path (str | Path): Path to the published JSON manifest.
        allow_runtime (bool): Also accept a sal-runtime-v1 manifest with only clean data.

    Returns:
        tuple[pd.DataFrame, dict]: Canonical rows and manifest metadata with UTC load time.

    Raises:
        DataLoadError: The manifest, artifact integrity or CSV schema is invalid.
    """
    from .data_loader import read_csv_records

    path, manifest = resolve_place_source(Path(manifest_path))
    artifacts = set(manifest.get("artifacts", {}))
    if allow_runtime and manifest.get("format") == "sal-runtime-v1":
        if artifacts != {"clean"}:
            raise DataLoadError("Expected one clean runtime place artifact")
    elif not {"clean", "review", "metadata"}.issubset(artifacts):
        raise DataLoadError("A complete place dataset manifest is required")
    try:
        frame = read_csv_records(path, PLACES_DTYPES)
        if tuple(frame.columns) != PLACES_COLUMNS:
            raise DataLoadError("Place snapshot does not match the canonical schema")
    except (TypeError, ValueError) as exc:
        raise DataLoadError(f"Invalid normalized place snapshot: {exc}") from exc
    return frame, {**manifest, "loaded_at": datetime.now(timezone.utc).isoformat()}
