"""Request and response models for REST v1."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt

from SeattleAsianLife.models import (
    AccessibilityStatus,
    CategoryAvailabilityStatus,
    FacilityType,
    InspectionStatus,
    MatchStatus,
    PlaceCategory,
    TransportationMode,
)

DatasetKey = Literal[
    "places", "inspections", "metro_gtfs", "sound_transit_gtfs", "seattle_bike",
    "seattle_offstreet", "seattle_street", "osm_parking",
]
DatasetStatus = Literal["loaded", "not_loaded", "error"]


class PlaceQuery(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    keyword: str | None = None
    category: PlaceCategory | None = None
    cuisine: str | None = None
    max_price: float | None = Field(default=None, ge=0)
    origin_lat: float | None = Field(default=None, ge=-90, le=90)
    origin_lon: float | None = Field(default=None, ge=-180, le=180)
    max_distance_m: float | None = Field(default=None, ge=0, le=50_000)
    limit: int = Field(default=50, ge=1, le=200)
    offset: NonNegativeInt = 0


class AccessibilityQuery(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    mode: TransportationMode | None = None
    radius_m: float = Field(default=500, ge=0, le=5000)
    include_restricted_parking: bool = True
    include_unverified_parking: bool = False
    include_street_parking: bool | None = None


class WireModel(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)


class ErrorDetail(WireModel):
    field: str | None = None
    reason: str


class ErrorPayload(WireModel):
    code: str
    message: str
    details: list[ErrorDetail] | None = None


class ErrorEnvelope(WireModel):
    error: ErrorPayload


class Place(WireModel):
    place_id: str
    name: str
    category: str
    source: str
    source_id: str
    cuisine: str | None = None
    address: str | None = None
    city: str | None = None
    zip_code: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    price: float | None = None
    website: str | None = None
    opening_hours: str | None = None
    updated_at: str | None = None
    distance_m: float | None = None


class PlaceSearch(WireModel):
    status: Literal["results", "empty"]
    places: list[Place]
    total_count: NonNegativeInt
    returned_count: NonNegativeInt
    limit: int
    offset: NonNegativeInt
    distance_unit: Literal["meters"]
    origin: tuple[float, float] | None = None
    distance_caveat: str | None = None
    message: str | None = None


class Violation(WireModel):
    violation_type: str | None
    violation_description: str | None
    violation_points: float | None


class InspectionEvent(WireModel):
    inspection_id: str
    establishment_id: str
    inspection_serial_num: str
    business_name: str
    inspection_date: str
    inspection_result: str
    violations: list[Violation]
    source: str
    address: str | None = None
    city: str | None = None
    zip_code: str | None = None
    inspection_type: str | None = None
    inspection_score: float | None = None
    grade: str | None = None
    inspection_closed_business: str | None = None


class InspectionSummary(WireModel):
    place_id: str
    status: InspectionStatus
    match_status: MatchStatus
    source: str
    disclaimer: str
    latest_inspection: InspectionEvent | None
    establishment_id: str | None = None
    message: str | None = None
    error_detail: str | None = None


class InspectionHistory(InspectionSummary):
    latest_inspection: InspectionEvent | None = None
    inspections: list[InspectionEvent]


class Facility(WireModel):
    facility_id: str
    facility_type: FacilityType | Literal["offstreet_parking_unknown"]
    name: str
    latitude: float
    longitude: float
    source: str
    source_id: str
    distance_m: float
    address: str | None = None
    capacity: NonNegativeInt | None = None
    parking_rate: str | None = None
    operating_hours: str | None = None
    restrictions: str | None = None
    route_ids: str | None = None
    updated_at: str | None = None
    access_status: str | None = None
    verification_status: str | None = None
    pricing_status: str | None = None
    source_provenance: dict[str, str | None] | None = None
    conflict_details: dict[str, object] | None = None


class CategoryAvailability(WireModel):
    status: CategoryAvailabilityStatus
    record_count: NonNegativeInt
    nearby_count: NonNegativeInt
    message: str | None = None


class Accessibility(WireModel):
    place_id: str
    status: AccessibilityStatus
    radius_m: float | None
    distance_unit: Literal["meters"]
    distance_caveat: str
    transit_stops: list[Facility]
    bicycle_parking: list[Facility]
    car_parking: list[Facility]
    destination: tuple[float, float] | None = None
    mode: TransportationMode | None = None
    message: str | None = None
    source_availability: dict[
        Literal["transit", "bicycle_parking", "car_parking"], CategoryAvailability
    ] | None = None


class PlaceDetail(WireModel):
    place: Place
    inspection_summary: InspectionSummary
    missing_fields: list[str]
    accessibility_summary: Accessibility | None = None
    map_url: str | None = None
    directions_url: str | None = None


class Health(WireModel):
    status: Literal["ok", "degraded"]
    package_version: str
    api_version: Literal["v1"] = "v1"


class Dataset(WireModel):
    source_key: DatasetKey
    label: str
    status: DatasetStatus
    record_count: NonNegativeInt | None = None
    last_updated: str | None = None
    retrieved_at: str | None = None
    license: str | None = None
    attribution: str | None = None
    note: str | None = None


class DataStatus(WireModel):
    status: Literal["ready", "partial", "unavailable"]
    sources: list[Dataset]
    caveat: str
    generated_at: str
