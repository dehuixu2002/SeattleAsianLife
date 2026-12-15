import { useState, useEffect, useRef } from "react";
import { PLACE_CATEGORIES, type PlaceCategory, type RequiredFacility, type SearchPlacesParams } from "../../types";
import { UW_ORIGIN_PRESETS } from "./SearchFilterBar";

const [redSquare, allen, odegaard, hub, district, capitol, chinatown] = UW_ORIGIN_PRESETS;
const MAX_SEARCH_DISTANCE_M = 50_000;

function parseDistanceMeters(input: string): { meters?: number; clamped?: boolean } {
  const kmMatch = input.match(
    /(?:within|under|less than|up to|radius(?:\s+of)?|<=?|方圆|周边)?\s*(\d+(?:\.\d+)?)\s*(?:(?:km|kilometers?|kilometres?)(?![a-z])|公里|千米)/i,
  );
  if (kmMatch?.[1]) {
    const raw = Math.round(Number(kmMatch[1]) * 1000);
    if (Number.isFinite(raw) && raw >= 0) {
      return { meters: Math.min(raw, MAX_SEARCH_DISTANCE_M), clamped: raw > MAX_SEARCH_DISTANCE_M };
    }
  }
  const miMatch = input.match(
    /(?:within|under|less than|up to|radius(?:\s+of)?|<=?|方圆|周边)?\s*(\d+(?:\.\d+)?)\s*(?:(?:miles?|mi)(?![a-z])|英里)/i,
  );
  if (miMatch?.[1]) {
    const raw = Math.round(Number(miMatch[1]) * 1609.344);
    if (Number.isFinite(raw) && raw >= 0) {
      return { meters: Math.min(raw, MAX_SEARCH_DISTANCE_M), clamped: raw > MAX_SEARCH_DISTANCE_M };
    }
  }
  if (/\bhalf\s*(?:a\s+)?mile\b|半英里/i.test(input)) {
    return { meters: 805 };
  }
  const mMatch = input.match(
    /(?:within|under|less than|up to|radius(?:\s+of)?|<=?|方圆|周边)?\s*(\d+(?:\.\d+)?)\s*(?:(?:meters?|metres?|m)(?![a-z])|米)/i,
  );
  if (mMatch?.[1]) {
    const raw = Math.round(Number(mMatch[1]));
    if (Number.isFinite(raw) && raw >= 0) {
      return { meters: Math.min(raw, MAX_SEARCH_DISTANCE_M), clamped: raw > MAX_SEARCH_DISTANCE_M };
    }
  }
  return {};
}

function parseFacilityRequirement(input: string): {
  required_facility?: RequiredFacility;
  include_restricted_parking?: boolean;
} {
  const bikePattern =
    /(?:with|has|have|near|nearby|prefer|need|require)?\s*(?:bicycle|bike)\s*(?:racks?|parking)|(?:有|带|附近有?|优先有?)\s*(?:自行车架|停自行车)/i;
  const bikeNegated =
    /\b(?:no|without|don'?t\s+need|do\s+not\s+need|not\s+need(?:ing)?|skip|ignore|exclude)\s+(?:bicycle|bike)\s*(?:racks?|parking)\b|\b(?:bicycle|bike)\s*(?:racks?|parking)\s+(?:not\s+needed|not\s+required|optional|unnecessary)\b|(?:不需要|不用|不需|无需|不要|免|没有必要|不必)\s*(?:考虑|要求)?\s*(?:自行车架|停自行车)/i.test(
      input,
    );
  if (!bikeNegated && bikePattern.test(input)) {
    return { required_facility: "bicycle_parking" };
  }

  const inputWithoutBike = input.replace(/(?:bicycle|bike)\s*(?:racks?|parking)/gi, "");
  const parkingNegated =
    /\b(?:no|without|don'?t\s+need|do\s+not\s+need|not\s+need(?:ing)?|skip|ignore|exclude|never\s+mind(?:\s+about)?)\s+(?:verified\s+|public\s+|car\s+|nearby\s+)?parking(?:\s+(?:lot|garage|needed|required))?\b|\bparking\s+(?:not\s+needed|not\s+required|optional|unnecessary)\b|(?:不需要|不用|不需|无需|不要|别考虑|不用管|免|没有必要|不必)\s*(?:考虑|管|要求)?\s*(?:核验|验证|官方|公共|附近|有)?\s*(?:的)?\s*停车(?:场|库)?|停车(?:不重要|不需要|不用|可选)/i.test(
      inputWithoutBike,
    );
  if (
    !parkingNegated &&
    /(?:with|has|have|near|nearby|prefer|need|require|verified|including|plus)?\s*(?:verified\s+)?(?:public\s+|car\s+)?parking(?:\s+(?:lot|garage|nearby))?|(?:有|含|带|附近有?|优先有?)?\s*(?:已?核验|验证|官方|公共)?\s*(?:的)?\s*停车(?:场|库)?|好停车|能停车/i.test(
      inputWithoutBike,
    )
  ) {
    const publicOnly = /\bpublic\s+parking\b|公共停车/i.test(inputWithoutBike);
    return {
      required_facility: "verified_parking",
      include_restricted_parking: !publicOnly,
    };
  }

  const transitNegated =
    /\b(?:no|without|don'?t\s+need|do\s+not\s+need|not\s+need(?:ing)?|skip|ignore|exclude)\s+(?:public\s+)?(?:transit|bus(?:\s+stops?)?|light\s+rail)\b|\b(?:transit|bus|light\s+rail)\s+(?:not\s+needed|not\s+required|optional|unnecessary)\b|(?:不需要|不用|不需|无需|不要|免|不必)\s*(?:公交|地铁|轻轨)/i.test(
      input,
    );
  if (
    !transitNegated &&
    /(?:with|has|have|near|nearby|prefer|access to|by)\s+(?:public\s+)?(?:transit|bus(?:\s+stops?)?|light\s+rail)|(?:有|靠近|附近有?)\s*(?:公交|地铁|轻轨)/i.test(
      input,
    )
  ) {
    return { required_facility: "transit" };
  }
  return {};
}

function extractPromptConstraints(input: string) {
  const priceMatch = input.match(
    /(?:under|below|max|maximum|up to|within|less than|<=?)\s*\$\s*(\d{1,3}(?:\.\d{1,2})?)|(?:\$\s*(\d{1,3}(?:\.\d{1,2})?)|(\d{1,3}(?:\.\d{1,2})?)\s*(?:dollars?|usd|美元|美金|刀|块))(?:\s*(?:or\s+less|or\s+under|以内|以下))/i,
  );
  const rawPrice = priceMatch?.[1] ?? priceMatch?.[2] ?? priceMatch?.[3];
  const maxPrice = rawPrice !== undefined ? Number(rawPrice) : undefined;
  const openNowNegated =
    /\b(?:no\s+need\s+to\s+be\s+open\s*now|not\s+(?:necessarily\s+)?open\s*now)\b|不用现在营业|不必现在营业/i.test(
      input,
    );
  const openNow =
    !openNowNegated &&
    /open\s*now|currently\s*open|open\s*right\s*now|现在营业|营业中|还开着|现在开门/i.test(input);
  const distance = parseDistanceMeters(input);
  const facility = parseFacilityRequirement(input);
  const nearUw = /(?<![a-z])uw(?![a-z])|university of washington|华大|华盛顿大学|campus/i.test(input);
  const unverifiable = /walk(?:ing)?\s*\d+\s*min|步行\s*\d+\s*分钟|空车位|guaranteed.*parking/i.test(input);
  return {
    maxPrice: maxPrice !== undefined && Number.isFinite(maxPrice) ? maxPrice : undefined,
    openNow,
    maxDistanceM: distance.meters,
    distanceClamped: Boolean(distance.clamped),
    nearUw,
    unverifiable,
    ...facility,
  };
}

function landmarks(input: string, nearUW: boolean) {
  const locations = [
    [district, /(?<![a-z])(?:ud|u[ -]?district|university district)(?![a-z])|大学区/i],
    [capitol, /cap(?:itol)? hill|国会山/i],
    [chinatown, /chinatown|international district|中国城|唐人街/i],
    [redSquare, /red\s*square|红场|红广场/i],
    [allen, /allen center|allen centre/i],
    [odegaard, /odegaard/i],
    [hub, /(?<![a-z])hub(?![a-z])/i],
  ] as const;
  const found = locations.map(([place, pattern]) => ({ place, index: input.search(pattern) }))
    .filter(item => item.index >= 0).sort((a, b) => a.index - b.index).map(item => item.place);
  if (nearUW && found.every(place => place === district)) found.push(redSquare);
  return found;
}

// The sample questions always work offline.
const examples: { prompt: string; filters: SearchPlacesParams }[] = [
  {
    prompt: "Vietnamese food between U District and UW Red Square",
    filters: { category: "restaurant", cuisine: "vietnamese", starts: [district, redSquare],
      origin_lat: district.lat, origin_lon: district.lon, limit: 5 },
  },
  {
    prompt: "Where can I find a café near UW?",
    filters: { category: "cafe", origin_lat: redSquare.lat, origin_lon: redSquare.lon, max_distance_m: 2000 },
  },
  {
    prompt: "Show me dim sum in Seattle",
    filters: { cuisine: "dim_sum" },
  },
  {
    prompt: "I need an Asian grocery store",
    filters: { category: "grocery" },
  },
];

export function AiSearchPreview({ onApply, connected = false }: { connected?: boolean; onApply: (filters: SearchPlacesParams) => void }) {
  const [question, setQuestion] = useState("");
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);
  const [local, setLocal] = useState(false);
  const [confirmSend, setConfirmSend] = useState(false);
  async function ask(send = false) {
    const points = landmarks(question, false);
    const food = [
      ["vietnamese", /\bvietnamese\b|越南菜?/i], ["sushi", /\bsushi\b|寿司/i],
      ["dim_sum", /\bdim\s*sum\b|点心|早茶/i], ["bubble_tea", /\bbubble\s*tea\b|\bboba\b|珍珠?奶茶/i],
      ["ramen", /\bramen\b|拉面/i], ["korean", /\bkorean\b|韩国菜?|韩餐/i],
      ["thai", /\bthai\b|泰国菜?|泰餐/i], ["chinese", /\bchinese\b|中餐|中国菜/i],
      ["japanese", /\bjapanese\b|日料|日本菜|日本料理/i], ["indian", /\bindian\b|印度菜?/i],
      ["teriyaki", /\bteriyaki\b|照烧/i], ["filipino", /\bfilipino\b|菲律宾菜?/i],
      ["taiwanese", /\btaiwanese\b|台湾菜?|台菜/i], ["poke", /\bpoke\b|波奇饭/i],
      ["hotpot", /\bhot\s*pot\b|火锅/i],
    ] as const;
    const matches = food.filter(([, pattern]) => pattern.test(question));
    const token = matches.length === 1 ? matches[0]?.[0] : undefined;
    const inferredCategory: PlaceCategory | undefined =
      /\bgrocer(?:y|ies)\b|\bsupermarket\b|\basian\s+market\b|中超|亚洲超市|亚超|超市|杂货店/i.test(question) ? "grocery"
      : /\bcaf[eé]\b|\bcoffee\b|咖啡[店馆]/i.test(question) ? "cafe"
      : undefined;
    const constraints = extractPromptConstraints(question);
    const pointsWithUw = points.length > 0 ? points : constraints.nearUw ? [redSquare] : [];
    const firstPoint = pointsWithUw[0];
    const hasConstraint =
      pointsWithUw.length > 0 ||
      constraints.maxPrice !== undefined ||
      constraints.openNow ||
      constraints.maxDistanceM !== undefined ||
      constraints.required_facility !== undefined;
    if ((token || inferredCategory) && hasConstraint) {
      if (pointsWithUw.length > 2) {
        setError("For two people, name two starting points, such as U District and UW Red Square.");
        return;
      }
      const next: SearchPlacesParams = {
        ...(token ? { cuisine: token } : {}),
        ...(inferredCategory
          ? { category: inferredCategory }
          : token === "bubble_tea"
            ? {}
            : { category: "restaurant" as const }),
        ...(constraints.maxPrice !== undefined ? { max_price: constraints.maxPrice } : {}),
        ...(constraints.openNow ? { open_now: true } : {}),
        ...(constraints.required_facility
          ? {
              required_facility: constraints.required_facility,
              include_restricted_parking: constraints.include_restricted_parking ?? true,
            }
          : {}),
        ...(firstPoint
          ? {
              starts: pointsWithUw,
              origin_lat: firstPoint.lat,
              origin_lon: firstPoint.lon,
              ...(pointsWithUw.length === 2 ? { limit: 5 } : {}),
              ...(constraints.maxDistanceM !== undefined
                ? { max_distance_m: constraints.maxDistanceM }
                : {}),
            }
          : {}),
      };
      setLocal(true);
      const notes: string[] = [];
      if (constraints.maxDistanceM !== undefined && !firstPoint) {
        notes.push("Specify a starting point (such as near UW) to apply the distance limit.");
      } else if (constraints.distanceClamped) {
        notes.push("Search radius exceeds 50,000 m API limit and was capped at 50,000 m.");
      }
      if (constraints.unverifiable) {
        notes.push("Note: Travel time minutes and live parking spots are unavailable; showing straight-line results and verified filters.");
      }
      setError(notes.join(" "));
      onApply(next);
      setOpen(false);
      return;
    }
    if (!connected || examples.some(example =>
      example.prompt.toLowerCase() === question.trim().toLowerCase())) return preview(question);
    if (!send) {
      setError("");
      setConfirmSend(true);
      return;
    }
    setConfirmSend(false);
    if (busy) return;
    setLocal(false);
    const controller = new AbortController();
    request.current = controller;
    setBusy(true);
    setError("");
    try {
      const response = await fetch("/api/v1/search-suggestion", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }), signal: AbortSignal.any([controller.signal, AbortSignal.timeout(25000)]),
      });
      if (response.status === 422) {
        setError("Use one cuisine or place type. Remove addresses and personal details.");
        return;
      }
      if (!response.ok) throw new Error();
      const { field, intent, near_uw } = await response.json();
      if (typeof near_uw !== "boolean" || typeof intent !== "string" ||
          (field === "category" ? !PLACE_CATEGORIES.includes(intent as PlaceCategory)
            : field !== "cuisine" || !/^[a-z_]{1,40}$/.test(intent))) throw new Error();
      const filters: SearchPlacesParams = field === "category"
        ? { category: intent as PlaceCategory } : { cuisine: intent };
      const constraints = extractPromptConstraints(question);
      if (constraints.openNow) filters.open_now = true;
      if (constraints.maxPrice !== undefined) filters.max_price = constraints.maxPrice;
      if (constraints.required_facility) {
        filters.required_facility = constraints.required_facility;
        filters.include_restricted_parking = constraints.include_restricted_parking ?? true;
      }
      const starts = landmarks(question, near_uw);
      if (starts.length > 2 || (starts.length < 2 &&
          /朋友|我们俩|friend|meet halfway|both of us/i.test(question))) {
        setError("For two people, name two starting points, such as U District and UW Red Square.");
        return;
      }
      const first = starts[0];
      if (first) {
        Object.assign(filters, {
          starts,
          origin_lat: first.lat,
          origin_lon: first.lon,
          ...(starts.length === 2 ? { limit: 5 } : {}),
          ...(constraints.maxDistanceM !== undefined
            ? { max_distance_m: constraints.maxDistanceM }
            : {}),
        });
      } else if (constraints.maxDistanceM !== undefined) {
        setError("Specify a starting point (such as near UW) to apply the distance limit.");
      }
      if (field === "cuisine" && /吃|restaurant|dinner|lunch/i.test(question)
          && intent !== "bubble_tea") filters.category = "restaurant";
      if (controller.signal.aborted) return;
      onApply(filters);
      setOpen(false);
    } catch {
      setError("AI search is unavailable. Try a sample below or use regular search.");
    } finally {
      setBusy(false);
    }
  }
  function preview(input: string) {
    setError("");
    setLocal(true);
    setConfirmSend(false);
    setQuestion(input);
    const example = examples.find(({ prompt }) => prompt.toLowerCase() === input.trim().toLowerCase());
    if (!example) return setError("Only the sample questions work for now. Try one above.");
    onApply(example.filters);
    setOpen(false);
  }
  return (
    <div className="sal-ai">
      <button type="button" className="sal-ai-toggle" aria-expanded={open}
        onClick={() => setOpen(!open)}>
        <span aria-hidden="true">✦</span> AI search <small>{local && !open ? "Matched locally" : connected ? "OpenRouter" : "Local preview"}</small>
        <span aria-hidden="true">{open ? "−" : "+"}</span>
      </button>
      {open && (
        <div className="sal-ai-body">
          <p>{connected
            ? "Try a cuisine between two landmarks. We ask before sending any question to OpenRouter."
            : "Ask about a cuisine between two landmarks or try a sample. Questions stay in this browser."}</p>
          <form aria-label="AI search preview" onSubmit={(event) => {
            event.preventDefault();
            void ask();
          }}>
            <textarea rows={3} onKeyDown={event => {
              if (event.key === "Enter" && !event.nativeEvent.isComposing && !event.shiftKey) {
                event.preventDefault();
                event.currentTarget.form?.requestSubmit();
              }
            }} disabled={busy} maxLength={300} aria-label="Ask about Seattle" placeholder="Ask about Seattle…" value={question}
              onChange={(event) => { setConfirmSend(false); setError(""); setQuestion(event.target.value); }} />
            <button type="submit" className="sal-btn sal-btn--primary" disabled={busy || !question.trim()}>{busy ? "Asking…" : "Ask"}</button>
          </form>
          {confirmSend && <div role="group" aria-label="Optional online search">
            <p>Local search couldn’t interpret this question. Send the text above to OpenRouter
              for classification? Leave out addresses and personal details.</p>
            <button type="button" className="sal-btn" onClick={() => void ask(true)}>Send to OpenRouter</button>
            <button type="button" className="sal-btn" onClick={() => setConfirmSend(false)}>Cancel</button>
          </div>}
          {examples.map(({ prompt }) => (
            <button type="button" disabled={busy} key={prompt} className="sal-ai-example"
              onClick={() => preview(prompt)}>{prompt}</button>
          ))}
          <div aria-live="polite">
            {error && <p>{error}</p>}
          </div>
        </div>
      )}
    </div>
  );
}
