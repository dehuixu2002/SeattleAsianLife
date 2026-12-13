import { useState } from "react";
import { PLACE_CATEGORIES, type PlaceCategory, type SearchPlacesParams } from "../../types";
import { UW_ORIGIN_PRESETS } from "./SearchFilterBar";

const redSquare = UW_ORIGIN_PRESETS[0];

// The three sample questions always work offline.
const examples: { prompt: string; explanation: string; filters: SearchPlacesParams }[] = [
  {
    prompt: "Where can I find a café near UW?",
    explanation: "Cafés within 2 km of UW Red Square, measured in a straight line.",
    filters: { category: "cafe", origin_lat: redSquare.lat, origin_lon: redSquare.lon, max_distance_m: 2000 },
  },
  {
    prompt: "Show me dim sum in Seattle",
    explanation: "Places tagged with dim sum, including those with other cuisines.",
    filters: { cuisine: "dim_sum" },
  },
  {
    prompt: "I need an Asian grocery store",
    explanation: "Grocery stores across Seattle. Product availability is unknown.",
    filters: { category: "grocery" },
  },
];

export function AiSearchPreview({ onApply, connected = false }: { connected?: boolean; onApply: (filters: SearchPlacesParams) => void }) {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<typeof examples[number] | null>();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function ask() {
    if (!connected) return preview(question);
    if (busy) return;
    setBusy(true);
    setAnswer(undefined);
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
      if (near_uw) Object.assign(filters, {
        origin_lat: redSquare.lat, origin_lon: redSquare.lon, max_distance_m: 2000,
      });
      setAnswer({ prompt: question, filters,
        explanation: `Suggested filter · ${intent.replaceAll("_", " ")} · ${near_uw
          ? "within 2 km of UW Red Square (straight line)" : "across Seattle"}. Only these filters apply.` });
    } catch {
      setError("AI search is unavailable. Try a sample below or use regular search.");
    } finally {
      setBusy(false);
    }
  }
  function preview(input: string) {
    setError("");
    setQuestion(input);
    setAnswer(examples.find(({ prompt }) => prompt.toLowerCase() === input.trim().toLowerCase()) ?? null);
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
              onChange={(event) => { setError(""); setQuestion(event.target.value); setAnswer(undefined); }} />
            <button type="submit" className="sal-btn sal-btn--primary" disabled={busy || !question.trim()}>{busy ? "Asking…" : "Ask"}</button>
          </form>
          {examples.map(({ prompt }) => (
            <button type="button" disabled={busy} key={prompt} className="sal-ai-example"
              onClick={() => preview(prompt)}>{prompt}</button>
          ))}
          <div aria-live="polite">
            {error && <p>{error}</p>}
            {answer === null && <p>Only the three sample questions work for now. Try one above.</p>}
            {answer && <>
              <p>{answer.explanation}</p>
              <button type="button" className="sal-btn sal-btn--primary"
                onClick={() => { onApply(answer.filters); setOpen(false); }}>
                Replace search filters &amp; show places
              </button>
            </>}
          </div>
        </div>
      )}
    </div>
  );
}
