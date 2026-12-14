import { useState, useEffect, useRef } from "react";
import { PLACE_CATEGORIES, type PlaceCategory, type SearchPlacesParams } from "../../types";
import { UW_ORIGIN_PRESETS } from "./SearchFilterBar";

const [redSquare, allen, odegaard, hub, district, capitol, chinatown] = UW_ORIGIN_PRESETS;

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
      ["vietnamese", /vietnamese|越南菜/i], ["sushi", /sushi|寿司/i],
      ["dim_sum", /dim sum|点心/i], ["bubble_tea", /bubble tea|奶茶/i],
      ["ramen", /ramen|拉面/i], ["korean", /korean|韩国菜/i],
      ["thai", /\bthai\b|泰国菜/i], ["chinese", /chinese|中餐/i],
      ["japanese", /japanese|日料/i], ["indian", /indian|印度菜/i],
    ] as const;
    const matches = food.filter(([, pattern]) => pattern.test(question));
    const token = matches.length === 1 ? matches[0]?.[0] : undefined;
    const priceMatch = question.match(/(?:under|below|max|less than|<=?)\s*\$\s*(\d{1,3}(?:\.\d{1,2})?)|\$?\s*(\d{1,3}(?:\.\d{1,2})?)\s*(?:以内|以下)/i);
    const maxPrice = priceMatch ? Number(priceMatch[1] ?? priceMatch[2]) : undefined;
    const wantOpenNow = /open\s*now|现在营业|营业中|还开着/i.test(question);
    const nearUwLocal = /(?<![a-z])uw(?![a-z])|university of washington|华大|华盛顿大学|campus/i.test(question);
    const pointsWithUw = points.length > 0 ? points : nearUwLocal ? [redSquare] : [];
    const firstPoint = pointsWithUw[0];
    const hasRichConstraints = (pointsWithUw.length === 2 || maxPrice !== undefined || wantOpenNow || pointsWithUw.length === 1) && token;
    if (token && hasRichConstraints) {
      const next: SearchPlacesParams = {
        cuisine: token,
        ...(token === "bubble_tea" ? {} : { category: "restaurant" as const }),
        ...(maxPrice !== undefined && Number.isFinite(maxPrice) ? { max_price: maxPrice } : {}),
        ...(wantOpenNow ? { open_now: true } : {}),
        ...(firstPoint ? {
          starts: pointsWithUw,
          origin_lat: firstPoint.lat,
          origin_lon: firstPoint.lon,
          ...(pointsWithUw.length === 2 ? { limit: 5 } : {}),
        } : {}),
      };
      setLocal(true);
      setError("");
      if (/walk(?:ing)?\s*\d+\s*min|步行\s*\d+\s*分钟|空车位|guaranteed.*parking/i.test(question)) {
        setError("Note: Travel time minutes and live parking spots are unavailable; showing straight-line results and verified filters.");
      }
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
      if (/open\s*now|现在营业|营业中|还开着/i.test(question)) filters.open_now = true;
      const starts = landmarks(question, near_uw);
      if (starts.length > 2 || (starts.length < 2 &&
          /朋友|我们俩|friend|meet halfway|both of us/i.test(question))) {
        setError("For two people, name two starting points, such as U District and UW Red Square.");
        return;
      }
      const first = starts[0];
      if (first) Object.assign(filters, {
        starts, origin_lat: first.lat, origin_lon: first.lon, limit: 5,
      });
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
