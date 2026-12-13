import { useState } from "react";
import type { SearchPlacesParams } from "../../types";
import { UW_ORIGIN_PRESETS } from "./SearchFilterBar";

const redSquare = UW_ORIGIN_PRESETS[0];

// Only the filter suggestion is simulated. The active places client supplies results.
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

export function AiSearchPreview({ onApply }: { onApply: (filters: SearchPlacesParams) => void }) {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<typeof examples[number] | null>();
  const [open, setOpen] = useState(false);
  function preview(input: string) {
    setQuestion(input);
    setAnswer(examples.find(({ prompt }) => prompt.toLowerCase() === input.trim().toLowerCase()) ?? null);
  }
  return (
    <div className="sal-ai">
      <button type="button" className="sal-ai-toggle" aria-expanded={open}
        onClick={() => setOpen(!open)}>
        <span aria-hidden="true">✦</span> AI search <small>Mock preview</small>
        <span aria-hidden="true">{open ? "−" : "+"}</span>
      </button>
      {open && (
        <div className="sal-ai-body">
          <p>Try a sample question. This preview uses preset answers and sends nothing to an AI service.</p>
          <form aria-label="AI search preview" onSubmit={(event) => {
            event.preventDefault();
            preview(question);
          }}>
            <input aria-label="Ask about Seattle" placeholder="Ask about Seattle…" value={question}
              onChange={(event) => { setQuestion(event.target.value); setAnswer(undefined); }} />
            <button type="submit" className="sal-btn sal-btn--primary" disabled={!question.trim()}>Ask</button>
          </form>
          {examples.map(({ prompt }) => (
            <button type="button" key={prompt} className="sal-ai-example"
              onClick={() => preview(prompt)}>{prompt}</button>
          ))}
          <div aria-live="polite">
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
