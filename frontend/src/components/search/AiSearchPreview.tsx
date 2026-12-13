import { useState } from "react";
import { PLACE_CATEGORIES, type PlaceCategory, type SearchPlacesParams } from "../../types";
import { UW_ORIGIN_PRESETS } from "./SearchFilterBar";

const [redSquare, allen, odegaard, hub, district] = UW_ORIGIN_PRESETS;

function landmarks(input: string, nearUW: boolean) {
  const locations = [
    [district, /(?<![a-z])(?:ud|u[ -]?district|university district)(?![a-z])|大学区/i],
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
  async function ask() {
    if (!connected) return preview(question);
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const response = await fetch("/api/v1/search-suggestion", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }), signal: AbortSignal.timeout(25000),
      });
      if (response.status === 422) {
        setError("Try one cuisine or place type, such as sushi near UW.");
        return;
      }
      if (!response.ok) throw new Error();
      const { field, intent, near_uw } = await response.json();
      if (typeof near_uw !== "boolean" || typeof intent !== "string" ||
          (field === "category" ? !PLACE_CATEGORIES.includes(intent as PlaceCategory)
            : field !== "cuisine" || !/^[a-z_]{1,40}$/.test(intent))) throw new Error();
      const filters: SearchPlacesParams = field === "category"
        ? { category: intent as PlaceCategory } : { cuisine: intent };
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
        <span aria-hidden="true">✦</span> AI search <small>{connected ? "OpenRouter" : "Mock preview"}</small>
        <span aria-hidden="true">{open ? "−" : "+"}</span>
      </button>
      {open && (
        <div className="sal-ai-body">
          <p>{connected
            ? "Ask sends your text to OpenRouter. Leave out personal details. Sample buttons work offline."
            : "Try a sample question. This preview uses preset answers and sends nothing to an AI service."}</p>
          <form aria-label="AI search preview" onSubmit={(event) => {
            event.preventDefault();
            void ask();
          }}>
            <input disabled={busy} maxLength={300} aria-label="Ask about Seattle" placeholder="Ask about Seattle…" value={question}
              onChange={(event) => { setError(""); setQuestion(event.target.value); }} />
            <button type="submit" className="sal-btn sal-btn--primary" disabled={busy || !question.trim()}>{busy ? "Asking…" : "Ask"}</button>
          </form>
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
