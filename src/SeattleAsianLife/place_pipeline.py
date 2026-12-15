"""Production-only Seattle scope, evidence triage, coverage and quality reporting."""

import json
from collections import Counter

import pandas as pd

from .data_processing import _clean_places
from .geospatial import calculate_distance
from .models import DataLoadError, validate_coordinates
from .place_classification import RULES_VERSION, classify_destination

UW_ORIGIN = (47.6559, -122.3095)
UW_RADIUS_M = 2000
CID_BOX = (-122.335, 47.587, -122.312, 47.606)


def process_candidates(records: list[dict], boundary: dict, *, curated: dict | None = None):
    """Keep only located, in-city candidates supported by explicit evidence.

    Generic loading/cleaning utilities remain geographically unrestricted. The
    boundary is a WGS84 Seattle Polygon/MultiPolygon, inclusive of its edge.
    Uncertain candidates never enter the published recommendation table.
    """
    try:
        from shapely.geometry import Point, shape
        from shapely.ops import unary_union
        from shapely.prepared import prep
    except ImportError as exc:
        raise DataLoadError(
            "Production geographic validation requires the optional 'osm' extra"
        ) from exc
    try:
        features = boundary["features"]
        geometries = [shape(feature["geometry"]) for feature in features]
        if not geometries or any(
            geom.geom_type not in {"Polygon", "MultiPolygon"} or not geom.is_valid or geom.is_empty
            for geom in geometries
        ):
            raise ValueError("A complete polygon boundary is required")
        city = unary_union(geometries)
        prepared_city = prep(city)
    except (KeyError, TypeError, ValueError) as exc:
        raise DataLoadError(f"Invalid Seattle boundary: {exc}") from exc
    eligible, review_rows, audit = [], [], []
    by_id = {r.get("source_id"): r for r in records}
    for record in records:
        rule = (curated or {}).get(record.get("source_id"), {})
        decision = classify_destination(record, curated)
        if rule.get("duplicate_of") and decision["reason"] == "curated_exclude":
            peer = by_id.get(rule["duplicate_of"])
            if not (
                peer and peer.get("address") and not record.get("address")
                and peer["address"] == rule.get("retained_address")
                and peer.get("name") == record.get("name")
                and classify_destination(peer, curated)["status"] == "confirmed"
                and all(validate_coordinates(r.get("latitude"), r.get("longitude"))
                        for r in (record, peer))
                and prepared_city.covers(Point(float(peer["longitude"]), float(peer["latitude"])))
                and calculate_distance(
                    (record["latitude"], record["longitude"]),
                    (peer["latitude"], peer["longitude"]),
                ) <= 100
            ):
                decision = classify_destination(record)
        row = {
            **record,
            "cuisine": decision["cuisine"] or None,
            "classification_status": decision["status"],
            "classification_reason": decision["reason"],
            "classification_evidence": json.dumps(decision["evidence"], ensure_ascii=False),
        }
        located = validate_coordinates(row.get("latitude"), row.get("longitude"))
        if located and decision["reason"] == "curated_include" and "location" in rule:
            location = rule["location"]
            if calculate_distance((row["latitude"], row["longitude"]), tuple(rule["anchor"])) > 40:
                row["classification_status"] = decision["status"] = "uncertain"
                row["classification_reason"] = decision["reason"] = "curation_location_mismatch"
            elif all(not row.get(k) or str(row[k]).casefold() == v.casefold()
                     for k, v in location.items()):
                row.update(location)
        geographic = (
            "inside_seattle"
            if located
            and prepared_city.covers(Point(float(row["longitude"]), float(row["latitude"])))
            else "outside_seattle"
            if located
            else "invalid_or_missing_coordinates"
        )
        row["geographic_status"] = geographic
        audit.append(row.copy())
        row["osm_tags"] = json.dumps(record.get("osm_tags", {}), sort_keys=True, ensure_ascii=False)
        if geographic != "inside_seattle":
            review_rows.append({**row, "review_status": "rejected", "review_reason": geographic})
        elif decision["status"] != "confirmed":
            review_rows.append(
                {**row, "review_status": decision["status"], "review_reason": decision["reason"]}
            )
        else:
            # Preserve the original value for schema checks before cuisine normalization.
            original = record.get("cuisine")
            if isinstance(original, str) and decision["reason"] == "curated_include":
                original = row["cuisine"]
            eligible.append({**row, "cuisine": original})
    columns = list(dict.fromkeys(key for record in eligible for key in record))
    for column in ("name", "category", "source", "source_id"):
        if column not in columns:
            columns.append(column)
    raw = pd.DataFrame(eligible, columns=columns)
    clean, cleaning_review = _clean_places(raw, check_cuisine=False)
    for record in cleaning_review.to_dict("records"):
        reason = record["review_reason"]
        review_rows.append(
            {**record, "review_status": "uncertain" if "conflicting" in reason else "rejected"}
        )
    review = pd.DataFrame(review_rows)
    for field in ("review_status", "review_reason"):
        if field not in review:
            review[field] = pd.Series(dtype="string")
    reasons = Counter(reason for row in review_rows for reason in row["review_reason"].split("; "))
    raw_frame = pd.DataFrame(records)

    def missing(frame):
        """Compute per-field missing counts and fractions for audit reporting."""
        result = {}
        for field in ("price", "address", "cuisine", "latitude", "longitude", "city"):
            values = frame[field] if field in frame else pd.Series([None] * len(frame))
            count = int(
                (values.isna() | values.astype("string").str.strip().eq("").fillna(False)).sum()
            )
            result[field] = {
                "missing": count,
                "total": len(frame),
                "fraction": count / len(frame) if len(frame) else None,
            }
        return result

    uw = (
        clean.apply(
            lambda row: (
                calculate_distance(UW_ORIGIN, (row["latitude"], row["longitude"])) <= UW_RADIUS_M
            ),
            axis=1,
        )
        if not clean.empty
        else pd.Series(dtype=bool)
    )
    west, south, east, north = CID_BOX
    cid = clean["latitude"].between(south, north) & clean["longitude"].between(west, east)
    report = {
        "rules_version": RULES_VERSION,
        "collections": {
            source_id: curated[source_id]["collection"]
            for source_id in clean.source_id
            if (curated or {}).get(source_id, {}).get("collection")
        },
        "source_type_counts": dict(
            Counter(
                str(row["source_id"]).split(":")[1].split("/")[0]
                if ":" in str(row.get("source_id") or "")
                else "unknown"
                for row in records
            )
        ),
        "geometry_method_counts": dict(
            Counter(row.get("geometry_method", "unspecified") for row in records)
        ),
        "boundary_bounds": list(city.bounds),
        "raw_candidate_count": len(records),
        "accepted_count": len(clean),
        "rejected_count": sum(row["review_status"] == "rejected" for row in review_rows),
        "uncertain_count": sum(row["review_status"] == "uncertain" for row in review_rows),
        "category_counts": {
            str(key): int(value) for key, value in clean["category"].value_counts().items()
        },
        "review_reasons": dict(reasons),
        "duplicate_count": sum("duplicate" in row["review_reason"] for row in review_rows),
        "conflict_count": sum("conflicting" in row["review_reason"] for row in review_rows),
        "outside_scope_count": reasons["outside_seattle"],
        "invalid_coordinates_count": reasons["invalid_or_missing_coordinates"],
        "classification_counts_before_scope": dict(
            Counter(row["classification_status"] for row in audit)
        ),
        "raw_missing": missing(raw_frame),
        "accepted_missing": missing(clean),
        "coverage": {
            "uw": {
                "origin": UW_ORIGIN,
                "radius_m": UW_RADIUS_M,
                "count": int(uw.sum()),
                "categories": clean.loc[uw, "category"].value_counts().to_dict(),
            },
            "chinatown_international_district": {
                "diagnostic_bbox": CID_BOX,
                "count": int(cid.sum()),
                "categories": clean.loc[cid, "category"].value_counts().to_dict(),
            },
        },
    }
    return clean, review, report, audit
