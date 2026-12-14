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

    keyword: str | None = Field(default=None, max_length=200)
    collection: Literal[
        "market", "books", "stationery", "homeware", "museum", "garden",
        "community", "bakery", "dessert", "tea",
    ] | None = None
    category: PlaceCategory | None = None
    cuisine: str | None = Field(default=None, max_length=80)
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
    street_limit: int = Field(default=100, ge=1, le=200)
    street_offset: NonNegativeInt = 0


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


class MenuSample(WireModel):
    item: str
    reference_url: str
    verified_at: str


class Place(WireModel):
    menu_sample: MenuSample | None = None
    place_id: str
    name: str
    collection: str | None = None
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
    street_total: NonNegativeInt = 0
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


AiOriginId = Literal[
    "none",
    "uw-red-square",
    "uw-allen",
    "uw-odegaard",
    "uw-hub",
    "device_location",
    "map_point",
]
AiPreferenceMode = Literal["cycling", "transit", "driving"]
AiInspectionPreference = Literal["satisfactory", "verified"]


class AiFilterDraftInput(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    keyword: str | None = None
    category: PlaceCategory | None = None
    cuisine: str | None = None
    max_price: float | None = Field(default=None, ge=0)
    origin_id: AiOriginId = "none"
    max_distance_m: float | None = Field(default=None, ge=0, le=50_000)
    facility_preference: AiPreferenceMode | None = None
    accessibility_radius_m: float = Field(default=500.0, ge=0, le=5_000)
    inspection_preference: AiInspectionPreference | None = None


class AiOriginContext(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    active_origin_id: AiOriginId = "none"
    active_origin_label: str | None = None
    has_device_location: bool = False
    has_map_origin: bool = False


class AiExecutionOrigin(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    device_lat: float | None = Field(default=None, ge=-90, le=90)
    device_lon: float | None = Field(default=None, ge=-180, le=180)
    map_lat: float | None = Field(default=None, ge=-90, le=90)
    map_lon: float | None = Field(default=None, ge=-180, le=180)


class AiSearchRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    query: str = Field(..., min_length=1, max_length=1_000)
    origin_context: AiOriginContext = Field(default_factory=AiOriginContext)
    execution_origin: AiExecutionOrigin | None = None
    previous_filters: AiFilterDraftInput | None = None
    include_restricted_parking: bool = True
    include_unverified_parking: bool = False


class AiParsedFilters(WireModel):
    keyword: str | None = None
    category: PlaceCategory | None = None
    cuisine: str | None = None
    max_price: float | None = None
    origin_id: AiOriginId = "none"
    max_distance_m: float | None = None
    facility_preference: AiPreferenceMode | None = None
    accessibility_radius_m: float = 500.0
    inspection_preference: AiInspectionPreference | None = None


class AiInspectionEvidence(WireModel):
    place_id: str
    place_name: str
    match_status: MatchStatus
    inspection_status: InspectionStatus
    latest_result: str | None = None
    latest_date: str | None = None
    latest_score: float | None = None
    summary: str


class AiFacilityEvidence(WireModel):
    place_id: str
    place_name: str
    preference: AiPreferenceMode
    evidence_status: Literal["confirmed", "unknown", "source_error"]
    matched_count: NonNegativeInt
    nearest_distance_m: float | None = None
    facility_names: list[str]
    category_status: CategoryAvailabilityStatus | AccessibilityStatus
    summary: str
    accessibility: Accessibility | None = None


class AiRelaxationOption(WireModel):
    id: str
    label: str
    changed_field: str
    extra_count: NonNegativeInt
    filters: AiParsedFilters


class AiTraceSummary(WireModel):
    model: str | None = None
    tools_called: list[str]
    tool_calls_used: NonNegativeInt
    max_tool_calls: NonNegativeInt
    duration_ms: float
    error_type: str | None = None


class AiSearchResponse(WireModel):
    status: Literal["ok", "empty", "needs_location", "model_error", "validation_error"]
    parsed_filters: AiParsedFilters
    search_result: PlaceSearch | None = None
    explanation: str
    facility_evidence: list[AiFacilityEvidence]
    inspection_evidence: list[AiInspectionEvidence] = Field(default_factory=list)
    relaxations: list[AiRelaxationOption]
    warnings: list[str]
    unverifiable_notices: list[str]
    missing_location_options: list[Literal["locate_me", "pick_on_map"]]
    origin_label: str | None = None
    trace: AiTraceSummary
    error_message: str | None = None
