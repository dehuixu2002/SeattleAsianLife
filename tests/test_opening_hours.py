from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
from fastapi.testclient import TestClient

from SeattleAsianLife.api.app import create_app
from SeattleAsianLife.api.dependencies import SnapshotStore
from SeattleAsianLife.opening_hours import evaluate_opening_hours
from SeattleAsianLife.search import search_places

LA = ZoneInfo("America/Los_Angeles")


def test_evaluates_weekday_ranges_and_multiple_intervals():
    rule = "Mo-Fr 11:00-14:30, 17:00-21:30; Sa,Su 12:00-22:00"
    assert (
        evaluate_opening_hours(rule, now=datetime(2026, 12, 14, 12, 0, tzinfo=LA)).status
        == "open"
    )
    lunch_break = evaluate_opening_hours(rule, now=datetime(2026, 12, 14, 15, 0, tzinfo=LA))
    assert lunch_break.status == "closed"
    assert lunch_break.next_open == "Opens at 5:00 PM"
    closing = evaluate_opening_hours(rule, now=datetime(2026, 12, 14, 21, 0, tzinfo=LA))
    assert closing.status == "open"
    assert closing.closing_soon is True
    assert (
        evaluate_opening_hours(rule, now=datetime(2026, 12, 19, 21, 50, tzinfo=LA)).status
        == "open"
    )


def test_evaluates_overnight_spillover_247_and_off_days():
    assert (
        evaluate_opening_hours("24/7", now=datetime(2026, 12, 14, 3, 0, tzinfo=LA)).status
        == "open"
    )

    overnight = "Mo-Th,Su 16:00-23:00; Fr,Sa 16:00-02:00"
    # Sunday 01:15 AM belongs to Saturday 16:00-02:00 shift.
    sunday_early = evaluate_opening_hours(overnight, now=datetime(2026, 12, 20, 1, 15, tzinfo=LA))
    assert sunday_early.status == "open"
    assert sunday_early.closing_soon is True
    assert (
        evaluate_opening_hours(overnight, now=datetime(2026, 12, 20, 2, 5, tzinfo=LA)).status
        == "closed"
    )

    with_off = "We-Mo 11:00-20:00; Tu off"
    tuesday = evaluate_opening_hours(with_off, now=datetime(2026, 12, 15, 12, 0, tzinfo=LA))
    assert tuesday.status == "closed"
    assert tuesday.today_hours == "Closed today"
    assert tuesday.next_open == "Opens tomorrow 11:00 AM"


def test_dst_transitions_and_unknown_rules_stay_conservative():
    rule = "Mo-Su 11:00-21:00"
    # Convert UTC timestamps across summer PDT (UTC-7) and winter PST (UTC-8).
    # 18:30 UTC in July is 11:30 PDT (open).
    july_dt = datetime(2026, 7, 10, 18, 30, tzinfo=ZoneInfo("UTC"))
    assert evaluate_opening_hours(rule, now=july_dt).status == "open"
    # 18:30 UTC in Dec is 10:30 PST (closed, before 11:00 AM Seattle time).
    dec_dt = datetime(2026, 12, 14, 18, 30, tzinfo=ZoneInfo("UTC"))
    assert evaluate_opening_hours(rule, now=dec_dt).status == "closed"

    for ambiguous in (
        None,
        "",
        "PH off; Mo-Su 11:00-21:00",
        "We-Su 17:00+",
        "Apr-Oct Mo-Su 10:00-20:00",
        "sunrise-sunset",
        "Mo off",
        "by appointment",
    ):
        # Unsupported rules remain unknown (or only explicit known closed on matching off-day).
        ev = evaluate_opening_hours(ambiguous, now=datetime(2026, 12, 15, 12, 0, tzinfo=LA))
        if ambiguous == "Mo off":
            assert ev.status == "unknown"  # Tuesday has no rule in "Mo off"
        else:
            assert ev.status == "unknown"


def test_search_places_and_api_filter_open_now_strictly(monkeypatch):
    places = pd.DataFrame([
        {
            "place_id": "p_open", "name": "Open Sushi", "category": "restaurant",
            "source": "osm", "source_id": "1", "cuisine": "sushi",
            "address": "1 Main St", "city": "Seattle", "zip_code": "98105",
            "latitude": 47.66, "longitude": -122.31, "price": 15.0,
            "website": None, "opening_hours": "24/7", "updated_at": None,
        },
        {
            "place_id": "p_unknown", "name": "Holiday Ambiguous", "category": "restaurant",
            "source": "osm", "source_id": "2", "cuisine": "sushi",
            "address": "2 Main St", "city": "Seattle", "zip_code": "98105",
            "latitude": 47.66, "longitude": -122.31, "price": 15.0,
            "website": None, "opening_hours": "24/7; PH off", "updated_at": None,
        },
        {
            "place_id": "p_closed", "name": "Closed Monday", "category": "restaurant",
            "source": "osm", "source_id": "3", "cuisine": "sushi",
            "address": "3 Main St", "city": "Seattle", "zip_code": "98105",
            "latitude": 47.66, "longitude": -122.31, "price": 15.0,
            "website": None, "opening_hours": "Tu-Su 11:00-20:00; Mo off", "updated_at": None,
        },
    ])
    monday_noon = datetime(2026, 12, 14, 12, 0, tzinfo=LA)
    res = search_places(places, open_now=True, now=monday_noon)
    assert [p["place_id"] for p in res["places"]] == ["p_open"]

    class SeattleClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant.astimezone(tz)

    monkeypatch.setattr("SeattleAsianLife.opening_hours.datetime", SeattleClock)
    app = create_app(lambda: SnapshotStore(places=places))
    with TestClient(app) as client:
        for instant, expected in (
            (monday_noon, ["p_open"]),
            (datetime(2026, 12, 15, 11, tzinfo=LA), ["p_open", "p_closed"]),
            (datetime(2026, 12, 15, 20, tzinfo=LA), ["p_open"]),
        ):
            resp = client.get("/api/v1/places", params={"open_now": "true"})
            assert resp.status_code == 200
            assert [p["place_id"] for p in resp.json()["places"]] == expected
