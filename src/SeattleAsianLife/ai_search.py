"""Bilingual AI search agent orchestrating structured parsing, tool calls, and relaxations."""

from __future__ import annotations

import json
import logging
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, Literal, Protocol

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from SeattleAsianLife.data_processing import _ASIAN_CUISINES
from SeattleAsianLife.geospatial import calculate_distance
from SeattleAsianLife.models import (
    DISTANCE_CAVEAT,
    DISTANCE_UNIT,
    INSPECTION_DISCLAIMER,
    PLACE_CATEGORIES,
    PlaceCategory,
    PlaceSearchRecord,
)
from SeattleAsianLife.search import search_places

from .api.accessibility_service import compute_place_accessibility
from .api.dependencies import SnapshotStore
from .api.schemas import (
    AiFacilityEvidence,
    AiInspectionEvidence,
    AiInspectionPreference,
    AiMeetingCandidate,
    AiOriginId,
    AiParsedFilters,
    AiPreferenceMode,
    AiRelaxationOption,
    AiSearchRequest,
    AiSearchResponse,
    AiTraceSummary,
)

logger = logging.getLogger(__name__)

DEFAULT_MAX_TOOL_CALLS = 8
DEFAULT_MODEL_TIMEOUT_S = 15.0
MAX_ACCESSIBILITY_CANDIDATES = 3
MAX_RELAXATION_OPTIONS = 2
MAX_DISTANCE_LIMIT_M = 50_000.0
MAX_ACCESSIBILITY_RADIUS_M = 5_000.0

UW_ORIGIN_COORDS: dict[str, tuple[float, float, str]] = {
    "uw-red-square": (47.6559, -122.3095, "UW Red Square"),
    "uw-allen": (47.6533, -122.3059, "UW Paul G. Allen Center"),
    "uw-odegaard": (47.6564, -122.3104, "UW Odegaard Library"),
    "uw-hub": (47.6555, -122.3051, "UW HUB"),
    "uw-u-district-station": (47.660301, -122.314132, "U District Link Station"),
    "capitol-hill": (47.6196, -122.3204, "Capitol Hill Link Station"),
    "chinatown-id": (47.5984, -122.3279, "Chinatown / International District"),
}

_CUISINE_ALIASES: dict[str, str] = {
    "寿司": "sushi",
    "点心": "dim_sum",
    "早茶": "dim_sum",
    "茶点": "dim_sum",
    "dim sum": "dim_sum",
    "dimsum": "dim_sum",
    "dim-sum": "dim_sum",
    "yum cha": "dim_sum",
    "拉面": "ramen",
    "日式拉面": "ramen",
    "面": "noodles",
    "面条": "noodles",
    "noodle": "noodles",
    "noodles": "noodles",
    "河粉": "pho",
    "越南粉": "pho",
    "越南河粉": "pho",
    "珍珠奶茶": "bubble_tea",
    "奶茶": "bubble_tea",
    "boba": "bubble_tea",
    "bubble tea": "bubble_tea",
    "bubble-tea": "bubble_tea",
    "火锅": "hotpot",
    "hot pot": "hotpot",
    "hot-pot": "hotpot",
    "中餐": "chinese",
    "中国菜": "chinese",
    "川菜": "sichuan",
    "四川菜": "sichuan",
    "粤菜": "cantonese",
    "广东菜": "cantonese",
    "台菜": "taiwanese",
    "台湾菜": "taiwanese",
    "台湾": "taiwanese",
    "日料": "japanese",
    "日本菜": "japanese",
    "日本料理": "japanese",
    "韩餐": "korean",
    "韩国菜": "korean",
    "韩料": "korean",
    "韩式烤肉": "korean_bbq",
    "韩国烤肉": "korean_bbq",
    "korean bbq": "korean_bbq",
    "korean barbecue": "korean_bbq",
    "泰餐": "thai",
    "泰国菜": "thai",
    "越南菜": "vietnamese",
    "印度菜": "indian",
    "马来菜": "malaysian",
    "马来西亚菜": "malaysian",
    "印尼菜": "indonesian",
    "菲律宾菜": "filipino",
    "新加坡菜": "singaporean",
    "饺子": "dumpling",
    "水饺": "dumpling",
    "锅贴": "dumpling",
    "dumplings": "dumpling",
    "乌冬": "udon",
    "乌冬面": "udon",
    "荞麦面": "soba",
    "照烧": "teriyaki",
    "越南法棍": "banh_mi",
    "banh mi": "banh_mi",
    "抹茶": "matcha",
    "亚洲菜": "asian",
    "亚裔": "asian",
}

_ORIGIN_ALIASES: dict[str, AiOriginId] = {
    "uw": "uw-red-square",
    "uw campus": "uw-red-square",
    "uw_campus": "uw-red-square",
    "uw-campus": "uw-red-square",
    "red square": "uw-red-square",
    "red_square": "uw-red-square",
    "uw-red-square": "uw-red-square",
    "华大": "uw-red-square",
    "华盛顿大学": "uw-red-square",
    "红广场": "uw-red-square",
    "allen": "uw-allen",
    "allen library": "uw-allen",
    "uw-allen": "uw-allen",
    "odegaard": "uw-odegaard",
    "odegaard library": "uw-odegaard",
    "uw-odegaard": "uw-odegaard",
    "hub": "uw-hub",
    "uw hub": "uw-hub",
    "uw-hub": "uw-hub",
    "ud": "uw-u-district-station",
    "u district": "uw-u-district-station",
    "u-district": "uw-u-district-station",
    "u district station": "uw-u-district-station",
    "u-district station": "uw-u-district-station",
    "uw-u-district-station": "uw-u-district-station",
    "udistrict": "uw-u-district-station",
    "轻轨站": "uw-u-district-station",
    "capitol hill": "capitol-hill",
    "cap hill": "capitol-hill",
    "capitol-hill": "capitol-hill",
    "国会山": "capitol-hill",
    "chinatown": "chinatown-id",
    "international district": "chinatown-id",
    "chinatown-id": "chinatown-id",
    "中国城": "chinatown-id",
    "唐人街": "chinatown-id",
    "near me": "device_location",
    "near_me": "device_location",
    "my location": "device_location",
    "my_location": "device_location",
    "current location": "device_location",
    "current_location": "device_location",
    "device": "device_location",
    "device_location": "device_location",
    "我附近": "device_location",
    "我这里": "device_location",
    "我的位置": "device_location",
    "当前位置": "device_location",
    "map": "map_point",
    "map_point": "map_point",
    "custom": "map_point",
    "地图选点": "map_point",
    "all seattle": "none",
    "seattle": "none",
    "all": "none",
    "none": "none",
}

_PREFERENCE_ALIASES: dict[str, AiPreferenceMode] = {
    "cycling": "cycling",
    "bicycle": "cycling",
    "bicycle_rack": "cycling",
    "bike": "cycling",
    "bike_rack": "cycling",
    "骑行": "cycling",
    "自行车": "cycling",
    "自行车架": "cycling",
    "单车": "cycling",
    "transit": "transit",
    "bus": "transit",
    "bus_stop": "transit",
    "light_rail": "transit",
    "light_rail_station": "transit",
    "rail": "transit",
    "subway": "transit",
    "link": "transit",
    "公交": "transit",
    "轻轨": "transit",
    "地铁": "transit",
    "公共交通": "transit",
    "driving": "driving",
    "car": "driving",
    "parking": "driving",
    "car_parking": "driving",
    "car_parking_lot": "driving",
    "parking_garage": "driving",
    "street_parking": "driving",
    "停车": "driving",
    "车位": "driving",
    "停车场": "driving",
    "开车": "driving",
}

_CATEGORY_ALIASES: dict[str, PlaceCategory] = {
    "restaurant": "restaurant",
    "restaurants": "restaurant",
    "food": "restaurant",
    "餐厅": "restaurant",
    "餐馆": "restaurant",
    "饭店": "restaurant",
    "cafe": "cafe",
    "coffee": "cafe",
    "tea": "cafe",
    "bakery": "cafe",
    "咖啡店": "cafe",
    "奶茶店": "cafe",
    "茶饮": "cafe",
    "grocery": "grocery",
    "supermarket": "grocery",
    "market": "grocery",
    "超市": "grocery",
    "亚超": "grocery",
    "生鲜": "grocery",
    "cultural": "cultural",
    "museum": "cultural",
    "文化": "cultural",
    "other": "other",
}


class AiModelError(Exception):
    """Typed failure from configuring, invoking, or validating the AI model."""

    def __init__(self, error_type: str, message: str):
        super().__init__(message)
        self.error_type = error_type


class ToolLimitExceededError(Exception):
    """Raised when an AI search run exceeds its allowed tool-call budget."""


@dataclass(frozen=True)
class ModelCompletion:
    """Raw structured response returned by a backend model client."""

    content: str
    model: str


class ModelClient(Protocol):
    """Minimal protocol implemented by OpenAI-compatible and test stub model clients."""

    @property
    def model_name(self) -> str:
        """Return the model identifier reported for observability traces."""
        ...

    def complete(self, messages: list[dict[str, str]], timeout_s: float) -> ModelCompletion:
        """Run one structured completion call within the caller-provided timeout."""
        ...


class ModelParsedIntent(BaseModel):
    """Strict Pydantic schema enforced on raw JSON returned by the intent parser model."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    keyword: str | None = None
    category: str | None = None
    cuisine: str | None = None
    max_price: float | None = None
    origin_id: str | None = None
    secondary_origin_id: str | None = None
    max_distance_m: float | None = None
    facility_preference: str | None = None
    accessibility_radius_m: float | None = None
    inspection_preference: str | None = None
    open_now: bool | None = None
    is_follow_up: bool = False
    clear_fields: list[
        Literal[
            "keyword",
            "category",
            "cuisine",
            "max_price",
            "origin_id",
            "secondary_origin_id",
            "max_distance_m",
            "facility_preference",
            "inspection_preference",
            "open_now",
        ]
    ] = Field(default_factory=list)
    unverifiable_requests: list[str] = Field(default_factory=list)


@dataclass(frozen=True)
class OpenAICompatibleConfig:
    """Configuration values resolved for calling an OpenAI-compatible Chat API."""

    api_key: str
    base_url: str
    model: str
    timeout_s: float


def load_model_config_from_env() -> OpenAICompatibleConfig | None:
    """Resolve OpenAI-compatible credentials from environment variables."""
    # Never claim an unrelated service credential from the developer's shell.
    api_key = os.getenv("SAL_AI_API_KEY", "").strip()
    if not api_key:
        return None
    base_url = os.getenv("SAL_AI_BASE_URL", "").strip().rstrip("/")
    if base_url not in {
        "https://api.openai.com/v1",
        "https://generativelanguage.googleapis.com/v1beta/openai",
        "https://openrouter.ai/api/v1",
    }:
        return None
    model = os.getenv("SAL_AI_MODEL", "").strip()
    if not model:
        return None
    timeout_raw = os.getenv("SAL_AI_TIMEOUT_S", "").strip()
    try:
        timeout_s = max(1.0, float(timeout_raw)) if timeout_raw else DEFAULT_MODEL_TIMEOUT_S
    except ValueError:
        timeout_s = DEFAULT_MODEL_TIMEOUT_S

    return OpenAICompatibleConfig(
        api_key=api_key,
        base_url=base_url,
        model=model,
        timeout_s=timeout_s,
    )


class OpenAICompatibleModelClient:
    """HTTP client calling an OpenAI-compatible Chat Completions endpoint via httpx."""

    def __init__(
        self,
        config: OpenAICompatibleConfig,
        transport: httpx.BaseTransport | None = None,
    ):
        self._config = config
        self._transport = transport

    @property
    def model_name(self) -> str:
        """Return the configured target LLM model identifier."""
        return self._config.model

    def complete(self, messages: list[dict[str, str]], timeout_s: float) -> ModelCompletion:
        """Send a JSON-mode chat completion request over httpx.

        Args:
            messages: Ordered chat turns (`role`, `content`) without raw GPS coordinates.
            timeout_s: Per-call timeout in seconds; falls back to config default if <= 0.

        Returns:
            ModelCompletion containing raw content text and reported model identifier.

        Raises:
            AiModelError: On HTTP errors, timeouts, transport failures, or malformed bodies.
        """
        effective_timeout = timeout_s if timeout_s > 0 else self._config.timeout_s
        headers = {
            "Authorization": f"Bearer {self._config.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self._config.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": messages,
        }
        try:
            with httpx.Client(
                timeout=effective_timeout, transport=self._transport, trust_env=False,
            ) as client:
                response = client.post(
                    f"{self._config.base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise AiModelError("model_timeout", "AI model request timed out.") from exc
        except httpx.HTTPError as exc:
            raise AiModelError("model_request_error", f"AI model request failed: {exc}") from exc

        if response.status_code >= 400:
            raise AiModelError(
                "model_http_error",
                f"AI model endpoint returned HTTP {response.status_code}.",
            )
        try:
            body = response.json()
            content = body["choices"][0]["message"]["content"]
            model_used = str(body.get("model") or self._config.model)
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise AiModelError(
                "output_validation_error",
                "AI model response payload was malformed.",
            ) from exc

        if not isinstance(content, str) or not content.strip():
            raise AiModelError("output_validation_error", "AI model returned empty content.")
        return ModelCompletion(content=content, model=model_used)


class _ToolBudget:
    """Tracks tool invocations and blocks runs that exceed `max_tool_calls`."""

    def __init__(self, max_tool_calls: int):
        self.max_tool_calls = max_tool_calls
        self.used = 0
        self.called: list[str] = []

    def consume(self, tool_name: str) -> None:
        """Record one tool invocation or raise if the per-run limit is exceeded."""
        if self.used + 1 > self.max_tool_calls:
            raise ToolLimitExceededError(
                f"AI search exceeded the tool-call limit ({self.max_tool_calls})."
            )
        self.used += 1
        self.called.append(tool_name)


def _contains_cjk(text: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff]", text))


def canonicalize_cuisine(value: str | None) -> str | None:
    """Map English or Chinese cuisine phrases to canonical `_ASIAN_CUISINES` tokens."""
    if value is None:
        return None
    cleaned = value.strip().lower()
    if not cleaned:
        return None
    if cleaned in _CUISINE_ALIASES:
        return _CUISINE_ALIASES[cleaned]
    snake = re.sub(r"[\s-]+", "_", cleaned)
    if snake in _CUISINE_ALIASES:
        return _CUISINE_ALIASES[snake]
    if snake in _ASIAN_CUISINES:
        return snake
    if cleaned in _ASIAN_CUISINES:
        return snake if snake in _ASIAN_CUISINES else cleaned
    return snake


def canonicalize_category(value: str | None) -> tuple[PlaceCategory | None, str | None]:
    """Normalize bilingual place categories to `PLACE_CATEGORIES` tokens.

    Args:
        value: Raw English or Chinese category label.

    Returns:
        Tuple of `(canonical_category, warning_or_none)`.
    """
    if value is None:
        return None, None
    cleaned = value.strip().lower()
    if not cleaned:
        return None, None
    if cleaned in _CATEGORY_ALIASES:
        return _CATEGORY_ALIASES[cleaned], None
    if cleaned in PLACE_CATEGORIES:
        return cleaned, None  # type: ignore[return-value]
    return None, f"Unsupported category '{value}' was ignored."


def canonicalize_origin(value: str | None) -> tuple[AiOriginId | None, str | None]:
    """Map campus preset names, `near me`, or map aliases to canonical `AiOriginId`.

    Args:
        value: Raw origin string extracted from natural-language queries.

    Returns:
        Tuple of `(origin_id, warning_or_none)`.
    """
    if value is None:
        return None, None
    cleaned = value.strip().lower()
    if not cleaned:
        return None, None
    if cleaned in _ORIGIN_ALIASES:
        return _ORIGIN_ALIASES[cleaned], None
    return None, f"Unrecognized origin '{value}'; using active/default origin instead."


def canonicalize_facility_preference(
    value: str | None,
) -> tuple[AiPreferenceMode | None, str | None]:
    """Normalize bilingual transit, cycling, and parking keywords to travel modes.

    Args:
        value: Raw user or model facility preference label.

    Returns:
        Tuple of `(transportation_mode, warning_or_none)`.
    """
    if value is None:
        return None, None
    cleaned = value.strip().lower()
    if not cleaned:
        return None, None
    if cleaned in _PREFERENCE_ALIASES:
        return _PREFERENCE_ALIASES[cleaned], None
    snake = re.sub(r"[\s-]+", "_", cleaned)
    if snake in _PREFERENCE_ALIASES:
        return _PREFERENCE_ALIASES[snake], None
    return None, f"Unsupported facility preference '{value}' was ignored."


def canonicalize_inspection_preference(
    value: str | None,
) -> tuple[AiInspectionPreference | None, str | None]:
    """Normalize food-safety keywords into `satisfactory` or `verified` filters.

    Args:
        value: Raw bilingual hygiene/inspection requirement string.

    Returns:
        Tuple of `(inspection_preference, warning_or_none)`.
    """
    if value is None:
        return None, None
    cleaned = value.strip().lower()
    if not cleaned:
        return None, None
    if cleaned in (
        "satisfactory",
        "pass",
        "passed",
        "safe",
        "clean",
        "food_safety",
        "food safety",
        "hygiene",
        "食检合格",
        "食品安全",
        "卫生",
        "合格",
    ):
        return "satisfactory", None
    if cleaned in ("verified", "inspected", "食检", "有食检"):
        return "verified", None
    return None, f"Unsupported inspection preference '{value}' was ignored."


def _detect_unverifiable_requests(query: str, model_items: list[str]) -> list[str]:
    notices: list[str] = []
    lowered = query.lower()
    is_zh = _contains_cjk(query)

    walk_time_pattern = re.compile(
        r"((走路|步行|walk|walking|drive|driving|transit|commute).{0,12}(\d+\s*(分钟|min|mins|minute|minutes))"
        r"|(\d+\s*(分钟|min|mins|minute|minutes)).{0,12}(walk|walking|foot|drive|transit))",
        re.IGNORECASE,
    )
    if walk_time_pattern.search(lowered) or any(
        any(token in item.lower() for token in ("walk", "time", "minute", "分钟", "走路", "步行"))
        for item in model_items
    ):
        notices.append(
            "无法按步行/驾车分钟数筛选：当前仅支持直线米数距离，不包含步行或通行时间。"
            if is_zh
            else "Travel times (such as walking minutes) cannot be verified: data only measures "
            "straight-line geographic distance in meters."
        )

    parking_guarantee_pattern = re.compile(
        r"(保证有.*车位|空车位|剩余车位|free\s+parking\s+guarante|guaranteed\s+.*parking|"
        r"available\s+spot|live\s+occupancy|real-?time\s+parking)",
        re.IGNORECASE,
    )
    if parking_guarantee_pattern.search(lowered) or any(
        any(
            token in item.lower()
            for token in ("free", "spot", "occupancy", "车位", "保证", "空位")
        )
        for item in model_items
    ):
        notices.append(
            "无法保证实时免费空车位：当前停车数据为静态快照，仅反映设施位置与公开/收费/核验规则，不含实时余位。"
            if is_zh
            else "Live parking availability or guaranteed free spots cannot be verified: parking "
            "data is a static snapshot of locations and access/verification policy only."
        )

    if not notices and model_items:
        for item in model_items:
            text = item.strip()
            if text and text not in notices:
                notices.append(text)
    return notices


def _build_parser_messages(request: AiSearchRequest) -> list[dict[str, str]]:
    """Build LLM prompt context using ONLY origin identifiers/flags (never raw coordinates)."""
    ctx_summary = {
        "active_origin_id": request.origin_context.active_origin_id,
        "has_device_location": request.origin_context.has_device_location,
        "has_map_origin": request.origin_context.has_map_origin,
    }
    previous = (
        request.previous_filters.model_dump() if request.previous_filters is not None else None
    )
    system_prompt = (
        "You are a structured search-intent parser for SeattleAsianLife.\n"
        "Convert bilingual Chinese/English restaurant & Asian-life search queries into strict JSON "
        "matching this exact schema:\n"
        "{\n"
        '  "keyword": string | null,\n'
        '  "category": "restaurant" | "cafe" | "grocery" | "cultural" | "other" | null,\n'
        '  "cuisine": string | null,\n'
        '  "max_price": number | null,\n'
        '  "origin_id": "none" | "uw-red-square" | "uw-allen" | "uw-odegaard" | "uw-hub" | '
        '"uw-u-district-station" | "capitol-hill" | "chinatown-id" | '
        '"device_location" | "map_point" | null,\n'
        '  "secondary_origin_id": same origin enum when user gives a friend/second meeting '
        "starting point, else null,\n"
        '  "max_distance_m": number | null,\n'
        '  "facility_preference": "cycling" | "transit" | "driving" | null,\n'
        '  "accessibility_radius_m": number | null,\n'
        '  "inspection_preference": "satisfactory" | "verified" | null,\n'
        '  "is_follow_up": boolean,\n'
        '  "clear_fields": string[],\n'
        '  "unverifiable_requests": string[]\n'
        "}\n"
        "Rules:\n"
        "1. Parse cuisine, budget (max_price), radius in meters (max_distance_m), and origin_id "
        "first; then parse facility_preference (cycling for bicycle/bike racks, transit for "
        "bus/light rail, driving for car parking).\n"
        "2. Use canonical lowercase cuisine tokens such as sushi, dim_sum, ramen, noodles, pho, "
        "bubble_tea, hotpot, chinese, japanese, korean, thai, vietnamese, taiwanese, sichuan, "
        "cantonese, dumpling, teriyaki, matcha, asian.\n"
        '3. If the user says "我附近" or "near me", set origin_id="device_location". '
        'If they specify "UW" or UW Red Square, set origin_id="uw-red-square".\n'
        "4. If previous_filters is provided and the query modifies only a subset of constraints "
        '(e.g. "预算改成 $30"), set is_follow_up=true and keep unmodified fields or '
        "leave them null unless listed in clear_fields.\n"
        "5. Put constraints that static place/transit/parking snapshots cannot verify "
        '(like "走路 10 分钟" or "保证有免费空车位") into unverifiable_requests.\n'
        "6. Output ONLY valid JSON, with no markdown fences."
    )
    user_payload = json.dumps(
        {
            "query": request.query,
            "origin_context": ctx_summary,
            "previous_filters": previous,
        },
        ensure_ascii=False,
    )
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_payload},
    ]


def _extract_json_object(raw: str) -> Any:
    stripped = raw.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*|\s*```$", "", stripped, flags=re.DOTALL).strip()
    return json.loads(stripped)


def _merge_and_validate_filters(
    raw_intent: ModelParsedIntent,
    request: AiSearchRequest,
) -> tuple[AiParsedFilters, list[str]]:
    warnings: list[str] = []
    prev = request.previous_filters
    is_follow_up = prev is not None and (
        raw_intent.is_follow_up
        or (
            raw_intent.origin_id is None
            and raw_intent.cuisine is None
            and raw_intent.category is None
        )
    )
    clear_set = set(raw_intent.clear_fields)

    keyword = raw_intent.keyword.strip() if isinstance(raw_intent.keyword, str) else None
    if keyword == "":
        keyword = None
    if is_follow_up and prev is not None and keyword is None and "keyword" not in clear_set:
        keyword = prev.keyword

    category, cat_warn = canonicalize_category(raw_intent.category)
    if cat_warn:
        warnings.append(cat_warn)
    if is_follow_up and prev is not None and category is None and "category" not in clear_set:
        category = prev.category

    cuisine = canonicalize_cuisine(raw_intent.cuisine)
    if is_follow_up and prev is not None and cuisine is None and "cuisine" not in clear_set:
        cuisine = prev.cuisine

    max_price = raw_intent.max_price
    if max_price is not None and max_price < 0:
        warnings.append("Negative budget is invalid and was ignored.")
        max_price = None
    if is_follow_up and prev is not None and max_price is None and "max_price" not in clear_set:
        max_price = prev.max_price

    parsed_origin, orig_warn = canonicalize_origin(raw_intent.origin_id)
    if orig_warn:
        warnings.append(orig_warn)
    if parsed_origin is not None:
        origin_id: AiOriginId = parsed_origin
    elif "origin_id" in clear_set:
        origin_id = "none"
    elif is_follow_up and prev is not None:
        origin_id = prev.origin_id
    else:
        origin_id = request.origin_context.active_origin_id

    parsed_secondary, sec_warn = canonicalize_origin(raw_intent.secondary_origin_id)
    if sec_warn:
        warnings.append(sec_warn)
    if parsed_secondary == "none":
        parsed_secondary = None
    secondary_origin_id: AiOriginId | None = parsed_secondary
    if (
        is_follow_up
        and prev is not None
        and secondary_origin_id is None
        and "secondary_origin_id" not in clear_set
    ):
        secondary_origin_id = prev.secondary_origin_id

    max_distance_m = raw_intent.max_distance_m
    if max_distance_m is not None:
        if max_distance_m < 0:
            warnings.append("Negative search radius is invalid and was ignored.")
            max_distance_m = None
        elif max_distance_m > MAX_DISTANCE_LIMIT_M:
            warnings.append(
                f"Search radius {int(max_distance_m)} m exceeds API limit and was capped at "
                f"{int(MAX_DISTANCE_LIMIT_M)} m."
            )
            max_distance_m = MAX_DISTANCE_LIMIT_M
    if (
        is_follow_up
        and prev is not None
        and max_distance_m is None
        and "max_distance_m" not in clear_set
    ):
        max_distance_m = prev.max_distance_m
    if max_distance_m is not None and origin_id == "none":
        warnings.append("Search radius requires an origin; clearing radius.")
        max_distance_m = None

    preference, pref_warn = canonicalize_facility_preference(raw_intent.facility_preference)
    if pref_warn:
        warnings.append(pref_warn)
    if (
        is_follow_up
        and prev is not None
        and preference is None
        and "facility_preference" not in clear_set
    ):
        preference = prev.facility_preference

    acc_radius = raw_intent.accessibility_radius_m
    if acc_radius is None:
        acc_radius = prev.accessibility_radius_m if (is_follow_up and prev is not None) else 500.0
    elif acc_radius < 0:
        warnings.append("Negative facility radius is invalid; defaulting to 500 m.")
        acc_radius = 500.0
    elif acc_radius > MAX_ACCESSIBILITY_RADIUS_M:
        warnings.append(
            f"Facility radius {int(acc_radius)} m exceeds API limit and was capped at "
            f"{int(MAX_ACCESSIBILITY_RADIUS_M)} m."
        )
        acc_radius = MAX_ACCESSIBILITY_RADIUS_M

    inspection_pref, insp_warn = canonicalize_inspection_preference(
        raw_intent.inspection_preference
    )
    if insp_warn:
        warnings.append(insp_warn)
    if (
        is_follow_up
        and prev is not None
        and inspection_pref is None
        and "inspection_preference" not in clear_set
    ):
        inspection_pref = prev.inspection_preference

    open_now = raw_intent.open_now
    if (
        is_follow_up
        and prev is not None
        and open_now is None
        and "open_now" not in clear_set
    ):
        open_now = prev.open_now

    return (
        AiParsedFilters(
            keyword=keyword,
            category=category,
            cuisine=cuisine,
            max_price=float(max_price) if max_price is not None else None,
            origin_id=origin_id,
            secondary_origin_id=secondary_origin_id,
            max_distance_m=float(max_distance_m) if max_distance_m is not None else None,
            facility_preference=preference,
            accessibility_radius_m=float(acc_radius),
            inspection_preference=inspection_pref,
            open_now=open_now,
        ),
        warnings,
    )


def _resolve_execution_origin(
    origin_id: AiOriginId,
    request: AiSearchRequest,
) -> tuple[tuple[float, float] | None, str | None, bool]:
    """Resolve `origin_id` to `(coords, label, needs_device_location)` outside the LLM."""
    if origin_id == "none":
        return None, None, False
    if origin_id in UW_ORIGIN_COORDS:
        lat, lon, label = UW_ORIGIN_COORDS[origin_id]
        return (lat, lon), label, False
    if origin_id == "device_location":
        exec_orig = request.execution_origin
        if (
            request.origin_context.has_device_location
            and exec_orig is not None
            and exec_orig.device_lat is not None
            and exec_orig.device_lon is not None
        ):
            return (
                (float(exec_orig.device_lat), float(exec_orig.device_lon)),
                f"My location ({exec_orig.device_lat:.4f}, {exec_orig.device_lon:.4f})",
                False,
            )
        return None, "Current location (not set)", True
    if origin_id == "map_point":
        exec_orig = request.execution_origin
        if (
            request.origin_context.has_map_origin
            and exec_orig is not None
            and exec_orig.map_lat is not None
            and exec_orig.map_lon is not None
        ):
            return (
                (float(exec_orig.map_lat), float(exec_orig.map_lon)),
                f"Map point ({exec_orig.map_lat:.4f}, {exec_orig.map_lon:.4f})",
                False,
            )
        return None, "Map point (not set)", True
    return None, None, False


def _run_search_for_filters(
    store: SnapshotStore,
    filters: AiParsedFilters,
    origin_coords: tuple[float, float] | None,
    secondary_coords: tuple[float, float] | None = None,
) -> dict:
    if store.places is None:
        return {
            "status": "empty",
            "places": [],
            "total_count": 0,
            "returned_count": 0,
            "limit": 50,
            "offset": 0,
            "distance_unit": DISTANCE_UNIT,
            "origin": origin_coords,
            "distance_caveat": DISTANCE_CAVEAT,
            "message": "The places snapshot is unavailable.",
        }
    result = search_places(
        store.places,
        keyword=filters.keyword,
        category=filters.category,
        cuisine=filters.cuisine,
        max_price=filters.max_price,
        origin=origin_coords,
        max_distance_m=filters.max_distance_m,
        open_now=bool(filters.open_now),
    )
    places = result["places"]
    meeting = []
    if origin_coords and secondary_coords:
        places, meeting = _rank_meeting_candidates(
            places, origin_coords, secondary_coords, filters.max_distance_m,
        )
    page = places[:50]
    payload: dict[str, Any] = {
        "status": "results" if places else "empty",
        "places": page,
        "meeting_candidates": meeting,
        "total_count": len(places),
        "returned_count": len(page),
        "limit": 50,
        "offset": 0,
        "distance_unit": result["distance_unit"],
        "origin": result.get("origin"),
        "distance_caveat": result.get("distance_caveat"),
    }
    if "message" in result:
        payload["message"] = result["message"]
    return payload


def _evaluate_candidate_evidence(
    store: SnapshotStore,
    place: PlaceSearchRecord,
    preference: AiPreferenceMode,
    radius_m: float,
    *,
    include_restricted_parking: bool,
    include_unverified_parking: bool,
    is_zh: bool,
) -> AiFacilityEvidence:
    acc = compute_place_accessibility(
        store,
        place,
        mode=preference,
        radius_m=radius_m,
        include_restricted_parking=include_restricted_parking,
        include_unverified_parking=include_unverified_parking,
    )
    key_map: dict[AiPreferenceMode, tuple[str, str]] = {
        "cycling": ("bicycle_parking", "bicycle_parking"),
        "transit": ("transit_stops", "transit"),
        "driving": ("car_parking", "car_parking"),
    }
    list_key, avail_key = key_map[preference]
    matched_list = acc.get(list_key, [])
    avail_entry = (acc.get("source_availability") or {}).get(avail_key)
    cat_status = (avail_entry or {}).get("status") or acc.get("status", "unknown")

    if matched_list:
        evidence_status: Literal["confirmed", "unknown", "source_error"] = "confirmed"
        nearest = matched_list[0].get("distance_m")
        names = [str(item.get("name") or item.get("facility_id")) for item in matched_list[:3]]
        summary = (
            f"已确认：附近 {int(radius_m)} 米内有 {len(matched_list)} 处设施"
            f"（最近约 {int(round(nearest))} m）。"
            if is_zh and nearest is not None
            else f"Confirmed: {len(matched_list)} matching facilities within {int(radius_m)} m "
            f"(nearest ~{int(round(nearest))} m)."
            if nearest is not None
            else f"Confirmed: {len(matched_list)} matching facilities."
        )
    elif acc.get("status") in ("unavailable", "error") or cat_status in ("not_loaded", "error"):
        evidence_status = "source_error"
        names = []
        nearest = None
        detail_msg = (avail_entry or {}).get("message") or acc.get("message") or cat_status
        summary = (
            f"数据源故障/未加载（{cat_status}）：无法确认周边设施。{detail_msg}"
            if is_zh
            else f"Facility source unavailable/error ({cat_status}): cannot confirm nearby "
            f"facilities. {detail_msg}"
        )
    elif acc.get("status") == "invalid_coordinates":
        evidence_status = "unknown"
        names = []
        nearest = None
        summary = (
            "未知：该地点缺少有效经纬度，无法查询周边设施。"
            if is_zh
            else "Unknown: destination coordinates are missing or invalid."
        )
    else:
        evidence_status = "unknown"
        names = []
        nearest = None
        summary = (
            f"未找到记录：附近 {int(radius_m)} 米内无符合条件的设施（含停车筛选规则）。"
            if is_zh
            else f"Unknown/none found: 0 eligible facilities within {int(radius_m)} m."
        )

    return AiFacilityEvidence(
        place_id=place["place_id"],
        place_name=place["name"],
        preference=preference,
        evidence_status=evidence_status,
        matched_count=len(matched_list),
        nearest_distance_m=float(nearest) if nearest is not None else None,
        facility_names=names,
        category_status=cat_status,
        summary=summary,
        accessibility=acc,
    )


def _evaluate_candidate_inspection(
    store: SnapshotStore,
    place: PlaceSearchRecord,
    *,
    is_zh: bool,
) -> AiInspectionEvidence:
    place_id = place["place_id"]
    if store.inspections is None:
        return AiInspectionEvidence(
            place_id=place_id,
            place_name=place["name"],
            match_status="unmatched",
            inspection_status="unavailable",
            summary=(
                "食检快照未加载，无法核查历史食检结果。"
                if is_zh
                else "Inspection snapshot is unavailable."
            ),
        )
    latest = store.inspections.latest(place_id)
    match_status = latest.get("match_status", "unmatched")
    insp_status = latest.get("status", "unavailable")
    event = latest.get("latest_inspection") or {}
    latest_result = event.get("inspection_result")
    latest_date = event.get("inspection_date")
    score_val = event.get("inspection_score")
    latest_score = float(score_val) if score_val is not None else None

    if insp_status == "available" and latest_result:
        if match_status == "confirmed":
            summary = (
                f"已匹配食检：{latest_result}（日期 {latest_date}）。"
                if is_zh
                else f"Confirmed inspection: {latest_result} on {latest_date}."
            )
        else:
            summary = (
                f"待复核匹配（uncertain）：{latest_result}（日期 {latest_date}）。"
                if is_zh
                else f"Uncertain match: {latest_result} on {latest_date}."
            )
    else:
        summary = (
            f"暂无已匹配食检记录（match_status={match_status}）。"
            if is_zh
            else f"No matched inspection record (match_status={match_status})."
        )

    return AiInspectionEvidence(
        place_id=place_id,
        place_name=place["name"],
        match_status=match_status,
        inspection_status=insp_status,
        latest_result=latest_result,
        latest_date=latest_date,
        latest_score=latest_score,
        summary=summary,
    )


def _probe_relaxations(
    store: SnapshotStore,
    base_filters: AiParsedFilters,
    origin_coords: tuple[float, float] | None,
    budget: _ToolBudget,
    is_zh: bool,
    *,
    has_price_data: bool = True,
    secondary_coords: tuple[float, float] | None = None,
) -> list[AiRelaxationOption]:
    candidates: list[tuple[str, str, str, AiParsedFilters]] = []

    if (
        origin_coords is not None
        and base_filters.max_distance_m is not None
        and base_filters.max_distance_m < MAX_DISTANCE_LIMIT_M
    ):
        wider_m = min(
            MAX_DISTANCE_LIMIT_M,
            max(base_filters.max_distance_m * 2.0, base_filters.max_distance_m + 1_000.0),
        )
        candidates.append(
            (
                "widen-radius",
                (
                    f"放宽搜索半径至 {int(wider_m)} m"
                    if is_zh
                    else f"Widen radius to {int(wider_m)} m"
                ),
                "max_distance_m",
                base_filters.model_copy(update={"max_distance_m": float(wider_m)}),
            )
        )
        if wider_m < MAX_DISTANCE_LIMIT_M:
            wider_far = min(MAX_DISTANCE_LIMIT_M, max(wider_m * 2.5, 5_000.0))
            candidates.append(
                (
                    "widen-radius-far",
                    (
                        f"进一步放宽半径至 {int(wider_far)} m"
                        if is_zh
                        else f"Widen radius to {int(wider_far)} m"
                    ),
                    "max_distance_m",
                    base_filters.model_copy(update={"max_distance_m": float(wider_far)}),
                )
            )

    if base_filters.max_price is not None:
        if has_price_data:
            higher_price = float(max(base_filters.max_price + 10.0, base_filters.max_price * 1.5))
            candidates.append(
                (
                    "raise-budget",
                    (
                        f"放宽预算至 ${int(round(higher_price))}"
                        if is_zh
                        else f"Raise max price to ${int(round(higher_price))}"
                    ),
                    "max_price",
                    base_filters.model_copy(update={"max_price": higher_price}),
                )
            )
        candidates.append(
            (
                "clear-price",
                "移除预算限制" if is_zh else "Remove max price filter",
                "max_price",
                base_filters.model_copy(update={"max_price": None}),
            )
        )

    if base_filters.open_now:
        candidates.append(
            (
                "clear-open-now",
                "不限现在是否营业" if is_zh else "Include places not currently open",
                "open_now",
                base_filters.model_copy(update={"open_now": False}),
            )
        )

    if base_filters.cuisine is not None:
        if base_filters.cuisine in (
            "dim_sum",
            "noodles",
            "dumpling",
            "hotpot",
            "cantonese",
            "sichuan",
        ):
            candidates.append(
                (
                    "broaden-cuisine-chinese",
                    '放宽菜系为 "chinese"' if is_zh else 'Broaden cuisine to "chinese"',
                    "cuisine",
                    base_filters.model_copy(update={"cuisine": "chinese"}),
                )
            )
        candidates.append(
            (
                "clear-cuisine",
                "取消菜系限制" if is_zh else "Remove cuisine filter",
                "cuisine",
                base_filters.model_copy(update={"cuisine": None}),
            )
        )

    if base_filters.keyword is not None:
        candidates.append(
            (
                "clear-keyword",
                "取消关键词限制" if is_zh else "Remove keyword filter",
                "keyword",
                base_filters.model_copy(update={"keyword": None}),
            )
        )

    found: list[AiRelaxationOption] = []
    seen_fields: set[str] = set()
    for opt_id, label, field_name, candidate_filters in candidates:
        if len(found) >= MAX_RELAXATION_OPTIONS:
            break
        # Keep distinct fields once a field already succeeded; try fallback wider radius only if
        # the first radius step yielded 0.
        if field_name in seen_fields:
            continue
        budget.consume(f"search_places:{opt_id}")
        probed = _run_search_for_filters(store, candidate_filters, origin_coords, secondary_coords)
        count = int(probed["total_count"])
        if count > 0:
            seen_fields.add(field_name)
            full_label = (
                f"{label}（可多找到 {count} 家）"
                if is_zh
                else f"{label} (+{count} places found)"
            )
            found.append(
                AiRelaxationOption(
                    id=opt_id,
                    label=full_label,
                    changed_field=field_name,
                    extra_count=count,
                    filters=candidate_filters,
                )
            )
    return found


def _resolve_secondary_origin(
    secondary_id: AiOriginId | None,
    request: AiSearchRequest,
) -> tuple[tuple[float, float] | None, str | None]:
    """Resolve optional second friend origin outside the LLM prompt."""
    if secondary_id is None or secondary_id == "none":
        return None, None
    if secondary_id in UW_ORIGIN_COORDS:
        lat, lon, label = UW_ORIGIN_COORDS[secondary_id]
        return (lat, lon), label
    exec_orig = request.execution_origin
    if (
        secondary_id == "map_point"
        and exec_orig is not None
        and exec_orig.secondary_lat is not None
        and exec_orig.secondary_lon is not None
    ):
        return (
            (float(exec_orig.secondary_lat), float(exec_orig.secondary_lon)),
            f"Friend point ({exec_orig.secondary_lat:.4f}, {exec_orig.secondary_lon:.4f})",
        )
    if (
        secondary_id == "device_location"
        and request.origin_context.has_device_location
        and exec_orig is not None
        and exec_orig.device_lat is not None
        and exec_orig.device_lon is not None
    ):
        return (
            (float(exec_orig.device_lat), float(exec_orig.device_lon)),
            f"My location ({exec_orig.device_lat:.4f}, {exec_orig.device_lon:.4f})",
        )
    return None, None


def _rank_meeting_candidates(
    places: list[PlaceSearchRecord],
    origin_a: tuple[float, float],
    origin_b: tuple[float, float],
    max_distance_m: float | None,
) -> tuple[list[PlaceSearchRecord], list[AiMeetingCandidate]]:
    """Rank places balancing distances from two origins by minimax then combined distance."""
    scored: list[tuple[float, float, PlaceSearchRecord, float, float]] = []
    for place in places:
        lat, lon = place.get("latitude"), place.get("longitude")
        if lat is None or lon is None:
            continue
        dist_a = calculate_distance(origin_a, (float(lat), float(lon)))
        dist_b = calculate_distance(origin_b, (float(lat), float(lon)))
        if max_distance_m is not None and (dist_a > max_distance_m or dist_b > max_distance_m):
            continue
        scored.append((max(dist_a, dist_b), dist_a + dist_b, place, dist_a, dist_b))
    scored.sort(key=lambda item: (item[0], item[1], str(item[2]["place_id"])))
    ordered_places = [item[2] for item in scored]
    meeting_top = [
        AiMeetingCandidate(
            place_id=str(item[2]["place_id"]),
            place_name=str(item[2]["name"]),
            cuisine=item[2].get("cuisine"),
            price=float(item[2]["price"]) if item[2].get("price") is not None else None,
            distance_a_m=float(item[3]),
            distance_b_m=float(item[4]),
            max_distance_m=float(item[0]),
            total_distance_m=float(item[1]),
            opening_hours=item[2].get("opening_hours"),
        )
        for item in scored[:5]
    ]
    return ordered_places, meeting_top


def _compose_explanation(
    *,
    is_zh: bool,
    filters: AiParsedFilters,
    origin_label: str | None,
    secondary_origin_label: str | None = None,
    meeting_candidates: list[AiMeetingCandidate] | None = None,
    search_result: dict | None,
    evidence: list[AiFacilityEvidence],
    inspection_evidence: list[AiInspectionEvidence],
    relaxations: list[AiRelaxationOption],
    needs_location: bool,
) -> str:
    if needs_location:
        if is_zh:
            return (
                "你请求在「我附近」搜索，但当前还没有设备定位。请点击 Locate me 获取位置，"
                "或在地图上手动选点（也可直接切换为 UW 校园或自定义筛选项）。"
            )
        return (
            "You asked to search near your current location, which is not set yet. "
            "Click Locate me or pick an origin on the map to run this search."
        )

    total = int(search_result["total_count"]) if search_result is not None else 0
    if total == 0:
        if relaxations:
            opts = "；".join(opt.label for opt in relaxations) if is_zh else "; ".join(
                opt.label for opt in relaxations
            )
            return (
                f"当前严格条件下找到 0 家地点。以下单条件放宽备选可供应用：{opts}。"
                "请点击 Apply 确认后再更新筛选。"
                if is_zh
                else f"Found 0 places matching all strict filters. Up to {len(relaxations)} "
                f"single-change options: {opts}. Click Apply to update filters."
            )
        return (
            "当前严格条件下找到 0 家地点，且放宽附近条件后仍未命中更多地点。"
            if is_zh
            else "Found 0 places matching all strict filters, and single-field relaxations did "
            "not yield additional matches."
        )

    parts: list[str] = []
    origin_txt = origin_label or ("全西雅图" if is_zh else "all Seattle")
    if secondary_origin_label and meeting_candidates:
        if is_zh:
            parts.append(
                f"已按两人起点（{origin_txt} & {secondary_origin_label}）平衡最大与总距离，"
                f"在 {total} 家候选里排出最方便的会合地点："
            )
            for mc in meeting_candidates[:3]:
                hrs = f"，营业时间快照：{mc.opening_hours}" if mc.opening_hours else ""
                parts.append(
                    f"• {mc.place_name}：距起点A {int(round(mc.distance_a_m))} m，"
                    f"距起点B {int(round(mc.distance_b_m))} m{hrs}"
                )
        else:
            parts.append(
                f"Ranked {total} places across two origins ({origin_txt} & "
                f"{secondary_origin_label}) minimizing max/total travel distance:"
            )
            for mc in meeting_candidates[:3]:
                hrs = f", snapshot hours: {mc.opening_hours}" if mc.opening_hours else ""
                parts.append(
                    f"- {mc.place_name}: {int(round(mc.distance_a_m))} m from A, "
                    f"{int(round(mc.distance_b_m))} m from B{hrs}"
                )
    elif is_zh:
        parts.append(f"在 {origin_txt} 条件下共找到 {total} 家符合硬约束的地点。")
    else:
        parts.append(f"Found {total} places matching your hard constraints ({origin_txt}).")

    if filters.facility_preference and evidence:
        confirmed = [e for e in evidence if e.evidence_status == "confirmed"]
        errors = [e for e in evidence if e.evidence_status == "source_error"]
        unknowns = [e for e in evidence if e.evidence_status == "unknown"]
        if is_zh:
            parts.append(
                f"已并行核查前 {len(evidence)} 个候选的 {filters.facility_preference} 可达性："
            )
            for ev in confirmed:
                parts.append(f"• {ev.place_name}：{ev.summary}")
            for ev in unknowns:
                parts.append(f"• {ev.place_name}：{ev.summary}")
            for ev in errors:
                parts.append(f"• {ev.place_name}：{ev.summary}")
        else:
            parts.append(
                f"Checked {filters.facility_preference} accessibility in parallel for top "
                f"{len(evidence)} candidates:"
            )
            for ev in [*confirmed, *unknowns, *errors]:
                parts.append(f"- {ev.place_name}: {ev.summary}")

    if filters.inspection_preference and inspection_evidence:
        parts.append(
            "已核查前 " + str(len(inspection_evidence)) + " 个候选的 King County 历史食检："
            if is_zh
            else f"Checked King County inspection history for top {len(inspection_evidence)} "
            "candidates:"
        )
        for item in inspection_evidence:
            prefix = "• " if is_zh else "- "
            parts.append(f"{prefix}{item.place_name}: {item.summary}")
        parts.append(INSPECTION_DISCLAIMER)

    return "\n".join(parts)


def run_ai_search(
    store: SnapshotStore,
    request: AiSearchRequest,
    *,
    model_client: ModelClient | None = None,
    max_tool_calls: int = DEFAULT_MAX_TOOL_CALLS,
) -> AiSearchResponse:
    """Execute one user-initiated bilingual AI Search run with strict guardrails and trace."""
    started = time.perf_counter()
    budget = _ToolBudget(max_tool_calls=max_tool_calls)
    is_zh = _contains_cjk(request.query)
    unverifiable_base = _detect_unverifiable_requests(request.query, [])
    fallback_filters = (
        AiParsedFilters(**request.previous_filters.model_dump())
        if request.previous_filters is not None
        else AiParsedFilters(origin_id=request.origin_context.active_origin_id)
    )

    client = model_client
    if client is None:
        config = load_model_config_from_env()
        if config is None:
            duration_ms = (time.perf_counter() - started) * 1000.0
            logger.warning(
                "ai_search failed model=%s tools=%s duration_ms=%.1f error_type=%s",
                None,
                budget.called,
                duration_ms,
                "model_unconfigured",
            )
            msg = (
                "AI 模型凭证未配置（缺少 SAL_AI_API_KEY / SAL_AI_BASE_URL / SAL_AI_MODEL）。"
                "你仍可继续使用普通搜索与 Locate me。"
                if is_zh
                else "AI model credentials are not configured. Normal search and Locate me "
                "remain available."
            )
            return AiSearchResponse(
                status="model_error",
                parsed_filters=fallback_filters,
                search_result=None,
                explanation=msg,
                facility_evidence=[],
                relaxations=[],
                warnings=[],
                unverifiable_notices=unverifiable_base,
                missing_location_options=[],
                origin_label=request.origin_context.active_origin_label,
                trace=AiTraceSummary(
                    model=None,
                    tools_called=[],
                    tool_calls_used=0,
                    max_tool_calls=max_tool_calls,
                    duration_ms=duration_ms,
                    error_type="model_unconfigured",
                ),
                error_message=msg,
            )
        client = OpenAICompatibleModelClient(config)

    model_name = client.model_name
    try:
        messages = _build_parser_messages(request)
        completion = client.complete(messages, DEFAULT_MODEL_TIMEOUT_S)
        model_name = completion.model
        raw_obj = _extract_json_object(completion.content)
        raw_intent = ModelParsedIntent.model_validate(raw_obj)
    except AiModelError as exc:
        duration_ms = (time.perf_counter() - started) * 1000.0
        logger.warning(
            "ai_search failed model=%s tools=%s duration_ms=%.1f error_type=%s",
            model_name,
            budget.called,
            duration_ms,
            exc.error_type,
        )
        friendly = (
            "AI 模型请求超时或不可用，你仍可继续使用普通搜索与 Locate me。"
            if is_zh
            else f"{exc} Normal search and Locate me remain available."
        )
        return AiSearchResponse(
            status="model_error",
            parsed_filters=fallback_filters,
            search_result=None,
            explanation=friendly,
            facility_evidence=[],
            relaxations=[],
            warnings=[],
            unverifiable_notices=unverifiable_base,
            missing_location_options=[],
            origin_label=request.origin_context.active_origin_label,
            trace=AiTraceSummary(
                model=model_name,
                tools_called=[],
                tool_calls_used=0,
                max_tool_calls=max_tool_calls,
                duration_ms=duration_ms,
                error_type=exc.error_type,
            ),
            error_message=friendly,
        )
    except (ValueError, ValidationError) as exc:
        duration_ms = (time.perf_counter() - started) * 1000.0
        logger.warning(
            "ai_search validation failed model=%s tools=%s duration_ms=%.1f error_type=%s",
            model_name,
            budget.called,
            duration_ms,
            "output_validation_error",
        )
        friendly = (
            "AI 返回的结构化条件校验失败，请重试或直接使用下方筛选项与 Locate me。"
            if is_zh
            else "AI output failed structured validation. Please retry or use the standard filters."
        )
        return AiSearchResponse(
            status="validation_error",
            parsed_filters=fallback_filters,
            search_result=None,
            explanation=friendly,
            facility_evidence=[],
            relaxations=[],
            warnings=[str(exc)],
            unverifiable_notices=unverifiable_base,
            missing_location_options=[],
            origin_label=request.origin_context.active_origin_label,
            trace=AiTraceSummary(
                model=model_name,
                tools_called=[],
                tool_calls_used=0,
                max_tool_calls=max_tool_calls,
                duration_ms=duration_ms,
                error_type="output_validation_error",
            ),
            error_message=friendly,
        )

    parsed_filters, warnings = _merge_and_validate_filters(raw_intent, request)
    unverifiable_notices = _detect_unverifiable_requests(
        request.query, raw_intent.unverifiable_requests
    )
    origin_coords, origin_label, needs_location = _resolve_execution_origin(
        parsed_filters.origin_id, request
    )
    secondary_coords, secondary_origin_label = _resolve_secondary_origin(
        parsed_filters.secondary_origin_id, request
    )

    if parsed_filters.secondary_origin_id not in (None, "none"):
        needs_location = needs_location or origin_coords is None or secondary_coords is None
    if needs_location:
        duration_ms = (time.perf_counter() - started) * 1000.0
        explanation = _compose_explanation(
            is_zh=is_zh,
            filters=parsed_filters,
            origin_label=origin_label,
            search_result=None,
            evidence=[],
            inspection_evidence=[],
            relaxations=[],
            needs_location=True,
        )
        logger.info(
            "ai_search completed model=%s tools=%s duration_ms=%.1f error_type=%s",
            model_name,
            budget.called,
            duration_ms,
            None,
        )
        return AiSearchResponse(
            status="needs_location",
            parsed_filters=parsed_filters,
            search_result=None,
            explanation=explanation,
            facility_evidence=[],
            relaxations=[],
            warnings=warnings,
            unverifiable_notices=unverifiable_notices,
            missing_location_options=["locate_me", "pick_on_map"],
            origin_label=origin_label,
            trace=AiTraceSummary(
                model=model_name,
                tools_called=budget.called,
                tool_calls_used=budget.used,
                max_tool_calls=max_tool_calls,
                duration_ms=duration_ms,
                error_type=None,
            ),
            error_message=None,
        )

    search_result: dict | None = None
    facility_evidence: list[AiFacilityEvidence] = []
    inspection_evidence: list[AiInspectionEvidence] = []
    meeting_candidates: list[AiMeetingCandidate] = []
    relaxations: list[AiRelaxationOption] = []
    error_type: str | None = None

    has_price_data = bool(
        store.places is not None
        and "price" in store.places.columns
        and store.places["price"].notna().any()
    )
    if parsed_filters.max_price is not None and store.places is not None and (
        "menu_sample" in store.places
    ):
        warnings.append(
            "预算只按有记录的单道菜标价筛选。其他菜品、税费和小费另计。"
            if is_zh else "Budgets use listed menu examples. Other items, tax and tips may vary."
        )
    if parsed_filters.max_price is not None and store.places is not None and not has_price_data:
        warnings.append(
            f"当前商家快照暂无价格数据（0/{len(store.places)} 家有价格），按预算筛选可能匹配 0 家。"
            if is_zh
            else f"Current places snapshot has no price data (0/{len(store.places)} populated); "
            "filtering by max price will match 0 places."
        )

    try:
        budget.consume("search_places")
        search_result = _run_search_for_filters(
            store, parsed_filters, origin_coords, secondary_coords,
        )
        meeting_candidates = search_result.pop("meeting_candidates", [])
        matched_places = search_result["places"]

        if parsed_filters.facility_preference is not None and matched_places:
            top_candidates = matched_places[:MAX_ACCESSIBILITY_CANDIDATES]
            for candidate in top_candidates:
                budget.consume(f"get_destination_accessibility:{candidate['place_id']}")
            with ThreadPoolExecutor(max_workers=MAX_ACCESSIBILITY_CANDIDATES) as pool:
                futures = [
                    pool.submit(
                        _evaluate_candidate_evidence,
                        store,
                        candidate,
                        parsed_filters.facility_preference,
                        parsed_filters.accessibility_radius_m,
                        include_restricted_parking=request.include_restricted_parking,
                        include_unverified_parking=request.include_unverified_parking,
                        is_zh=is_zh,
                    )
                    for candidate in top_candidates
                ]
                facility_evidence = [future.result() for future in futures]

        if parsed_filters.inspection_preference is not None and matched_places:
            top_candidates = matched_places[:MAX_ACCESSIBILITY_CANDIDATES]
            for candidate in top_candidates:
                budget.consume(f"get_place_inspections:{candidate['place_id']}")
            with ThreadPoolExecutor(max_workers=MAX_ACCESSIBILITY_CANDIDATES) as pool:
                insp_futures = [
                    pool.submit(
                        _evaluate_candidate_inspection,
                        store,
                        candidate,
                        is_zh=is_zh,
                    )
                    for candidate in top_candidates
                ]
                inspection_evidence = [future.result() for future in insp_futures]

        if not matched_places:
            relaxations = _probe_relaxations(
                store,
                parsed_filters,
                origin_coords,
                budget,
                is_zh=is_zh,
                has_price_data=has_price_data,
                secondary_coords=secondary_coords,
            )
    except ToolLimitExceededError as exc:
        error_type = "tool_limit_exceeded"
        warnings.append(str(exc))

    duration_ms = (time.perf_counter() - started) * 1000.0
    status: Literal["ok", "empty"] = (
        "ok" if (search_result is not None and search_result["total_count"] > 0) else "empty"
    )
    explanation = _compose_explanation(
        is_zh=is_zh,
        filters=parsed_filters,
        origin_label=origin_label,
        secondary_origin_label=secondary_origin_label,
        meeting_candidates=meeting_candidates,
        search_result=search_result,
        evidence=facility_evidence,
        inspection_evidence=inspection_evidence,
        relaxations=relaxations,
        needs_location=False,
    )
    logger.info(
        "ai_search completed model=%s tools=%s duration_ms=%.1f error_type=%s",
        model_name,
        budget.called,
        duration_ms,
        error_type,
    )
    return AiSearchResponse(
        status=status,
        parsed_filters=parsed_filters,
        search_result=search_result,
        explanation=explanation,
        facility_evidence=facility_evidence,
        inspection_evidence=inspection_evidence,
        relaxations=relaxations,
        warnings=warnings,
        unverifiable_notices=unverifiable_notices,
        missing_location_options=[],
        origin_label=origin_label,
        secondary_origin_label=secondary_origin_label,
        meeting_candidates=meeting_candidates,
        trace=AiTraceSummary(
            model=model_name,
            tools_called=budget.called,
            tool_calls_used=budget.used,
            max_tool_calls=max_tool_calls,
            duration_ms=duration_ms,
            error_type=error_type,
        ),
        error_message=None,
    )
