import { useState, type FormEvent } from "react";
import type { AiSearchState } from "../../hooks";
import type {
  AiOriginId,
  AiParsedFilters,
  AiPreferenceMode,
  AiRelaxationOption,
} from "../../types";
import { UW_ORIGIN_PRESETS } from "./SearchFilterBar";

export interface AiSearchPanelProps {
  aiState: AiSearchState;
  hasDeviceLocation: boolean;
  hasMapOrigin: boolean;
  isLocating: boolean;
  onSubmitQuery: (query: string) => void;
  onUpdateDraft: (updater: (current: AiParsedFilters) => AiParsedFilters) => void;
  onApplyDraft: (draft: AiParsedFilters) => void;
  onApplyRelaxation: (option: AiRelaxationOption) => void;
  onSelectPlace: (placeId: string) => void;
  onLocateMe: () => void;
  onClear: () => void;
}

const EVIDENCE_LABELS: Record<"confirmed" | "unknown" | "source_error", string> = {
  confirmed: "Confirmed",
  unknown: "Unknown",
  source_error: "Source error",
};

const QUICK_AI_PROMPTS = [
  { label: "UW 寿司 ≤$25 · 1km", query: "UW 附近 1 公里、$25 以内吃寿司" },
  { label: "我附近点心 + 自行车架", query: "我附近找点心，优先有自行车架" },
  { label: "窄半径放宽测试", query: "UW 附近 100 米、$25 以内吃寿司" },
] as const;

export function AiSearchPanel({
  aiState,
  hasDeviceLocation,
  hasMapOrigin,
  isLocating,
  onSubmitQuery,
  onUpdateDraft,
  onApplyDraft,
  onApplyRelaxation,
  onSelectPlace,
  onLocateMe,
  onClear,
}: AiSearchPanelProps) {
  const [queryText, setQueryText] = useState("");
  const response = aiState.response;
  const draft = aiState.draftFilters;

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    onSubmitQuery(queryText);
  };

  return (
    <section
      className="sal-ai-panel"
      aria-label="AI Search assistant"
    >
      <p>AI sends your question and previous filters to the configured provider.
        Leave out addresses and personal details. Regular search stays available.</p>
      <form className="sal-ai-form" onSubmit={handleSubmit}>
        <label className="sal-ai-input-wrap">
          <span className="sal-ai-label">AI Search (中文 / English)</span>
          <input
            type="text"
            name="ai_query"
            placeholder="e.g. UW 附近 1 公里、$25 以内吃寿司 / dim sum near me with bike racks"
            value={queryText}
            onChange={(event) => setQueryText(event.target.value)}
          />
        </label>
        <div className="sal-actions">
          <button
            type="submit"
            className="sal-btn sal-btn--primary"
            disabled={aiState.status === "loading"}
          >
            {aiState.status === "loading" ? "Searching with AI..." : "AI Search"}
          </button>
          {response || aiState.error ? (
            <button
              type="button"
              className="sal-btn"
              onClick={() => {
                setQueryText("");
                onClear();
              }}
            >
              Clear AI
            </button>
          ) : null}
        </div>
      </form>

      <div className="sal-ai-chips" aria-label="Example AI prompts">
        <span className="sal-muted">Examples:</span>
        {QUICK_AI_PROMPTS.map((sample) => (
          <button
            key={sample.query}
            type="button"
            className="sal-chip-btn"
            onClick={() => setQueryText(sample.query)}
          >
            {sample.label}
          </button>
        ))}
      </div>

      {aiState.error ? (
        <div className="sal-ai-alert" role="alert">
          <strong>AI Search notice:</strong> {aiState.error} Standard Search filters and Locate me remain available.
        </div>
      ) : null}

      {response ? (
        <div className="sal-ai-body">
          <p className="sal-ai-explanation">{response.explanation}</p>

          {response.warnings.length > 0 ? (
            <ul className="sal-ai-warnings" aria-label="AI parameter adjustments">
              {response.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          ) : null}

          {response.unverifiable_notices.length > 0 ? (
            <ul className="sal-ai-warnings" aria-label="Unverifiable constraint notices">
              {response.unverifiable_notices.map((notice) => (
                <li key={notice}>{notice}</li>
              ))}
            </ul>
          ) : null}

          {response.missing_location_options.length > 0 ? (
            <div className="sal-ai-missing-origin" role="status">
              <span>Device location is not set yet:</span>
              <div className="sal-actions">
                <button
                  type="button"
                  className="sal-btn sal-btn--primary"
                  disabled={isLocating}
                  onClick={onLocateMe}
                >
                  {isLocating ? "Locating..." : "Locate me"}
                </button>
                <span className="sal-muted">
                  Or use &ldquo;Pick origin on map&rdquo; in the map panel below.
                </span>
              </div>
            </div>
          ) : null}

          {draft ? (
            <div className="sal-ai-draft" aria-label="Parsed AI filters">
              <div className="sal-ai-draft-grid">
                <label className="sal-field">
                  <span>AI parsed cuisine</span>
                  <input
                    type="text"
                    value={draft.cuisine ?? ""}
                    placeholder="Any"
                    onChange={(event) => {
                      const val = event.target.value.trim();
                      onUpdateDraft((cur) => ({
                        ...cur,
                        cuisine: val ? val : null,
                      }));
                    }}
                  />
                </label>

                <label className="sal-field">
                  <span>AI parsed max price ($)</span>
                  <input
                    type="text"
                    inputMode="decimal"
                    value={draft.max_price != null ? String(draft.max_price) : ""}
                    placeholder="Any"
                    onChange={(event) => {
                      const raw = event.target.value.trim();
                      if (!raw) {
                        onUpdateDraft((cur) => ({ ...cur, max_price: null }));
                        return;
                      }
                      const parsed = Number(raw);
                      if (Number.isFinite(parsed) && parsed >= 0) {
                        onUpdateDraft((cur) => ({ ...cur, max_price: parsed }));
                      }
                    }}
                  />
                </label>

                <label className="sal-field">
                  <span>AI parsed origin</span>
                  <select
                    value={draft.origin_id}
                    onChange={(event) => {
                      const nextOrigin = event.target.value as AiOriginId;
                      onUpdateDraft((cur) => ({
                        ...cur,
                        origin_id: nextOrigin,
                        max_distance_m:
                          nextOrigin === "none" ? null : cur.max_distance_m,
                      }));
                    }}
                  >
                    <option value="none">All Seattle (no origin)</option>
                    {UW_ORIGIN_PRESETS.map((preset) => (
                      <option key={preset.id} value={preset.id}>
                        {preset.label}
                      </option>
                    ))}
                    <option value="device_location" disabled={!hasDeviceLocation && draft.origin_id !== "device_location"}>
                      {hasDeviceLocation ? "My location (device)" : "My location (not located)"}
                    </option>
                    <option value="map_point" disabled={!hasMapOrigin && draft.origin_id !== "map_point"}>
                      {hasMapOrigin ? "Map point" : "Map point (not picked)"}
                    </option>
                  </select>
                </label>

                <label className="sal-field">
                  <span>AI parsed radius (m)</span>
                  <input
                    type="text"
                    inputMode="decimal"
                    disabled={draft.origin_id === "none"}
                    value={draft.max_distance_m != null ? String(draft.max_distance_m) : ""}
                    placeholder="Any"
                    onChange={(event) => {
                      const raw = event.target.value.trim();
                      if (!raw) {
                        onUpdateDraft((cur) => ({ ...cur, max_distance_m: null }));
                        return;
                      }
                      const parsed = Number(raw);
                      if (Number.isFinite(parsed) && parsed >= 0 && parsed <= 50_000) {
                        onUpdateDraft((cur) => ({ ...cur, max_distance_m: parsed }));
                      }
                    }}
                  />
                </label>

                <label className="sal-field">
                  <span>AI parsed facility preference</span>
                  <select
                    value={draft.facility_preference ?? ""}
                    onChange={(event) => {
                      const val = event.target.value as AiPreferenceMode | "";
                      onUpdateDraft((cur) => ({
                        ...cur,
                        facility_preference: val === "" ? null : val,
                      }));
                    }}
                  >
                    <option value="">None</option>
                    <option value="cycling">Bicycle rack (cycling)</option>
                    <option value="transit">Transit stops (transit)</option>
                    <option value="driving">Car parking (driving)</option>
                  </select>
                </label>
              </div>
              <div className="sal-actions">
                <button
                  type="button"
                  className="sal-btn"
                  onClick={() => onApplyDraft(draft)}
                >
                  Apply edited filters
                </button>
              </div>
            </div>
          ) : null}

          {response.facility_evidence.length > 0 ? (
            <div className="sal-ai-evidence" aria-label="Facility verification for top candidates">
              <p className="sal-ai-subheading">
                Top {response.facility_evidence.length} candidate accessibility check:
              </p>
              <ul className="sal-ai-evidence-list">
                {response.facility_evidence.map((ev) => (
                  <li key={ev.place_id} className="sal-ai-evidence-item">
                    <div className="sal-ai-evidence-head">
                      <button
                        type="button"
                        className="sal-link-btn"
                        onClick={() => onSelectPlace(ev.place_id)}
                      >
                        {ev.place_name}
                      </button>
                      <span
                        className={`sal-ai-badge sal-ai-badge--${ev.evidence_status}`}
                      >
                        {EVIDENCE_LABELS[ev.evidence_status]}
                      </span>
                    </div>
                    <p className="sal-muted">{ev.summary}</p>
                    {ev.facility_names.length > 0 ? (
                      <p className="sal-muted">
                        Facilities: {ev.facility_names.join(", ")}
                      </p>
                    ) : null}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          {response.inspection_evidence && response.inspection_evidence.length > 0 ? (
            <div className="sal-ai-evidence" aria-label="Food safety inspection check">
              <p className="sal-ai-subheading">
                Top {response.inspection_evidence.length} candidate King County inspection check:
              </p>
              <ul className="sal-ai-evidence-list">
                {response.inspection_evidence.map((ev) => (
                  <li key={ev.place_id} className="sal-ai-evidence-item">
                    <div className="sal-ai-evidence-head">
                      <button
                        type="button"
                        className="sal-link-btn"
                        onClick={() => onSelectPlace(ev.place_id)}
                      >
                        {ev.place_name}
                      </button>
                      <span className="sal-ai-badge">
                        {ev.match_status}
                      </span>
                    </div>
                    <p className="sal-muted">{ev.summary}</p>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          {response.relaxations.length > 0 ? (
            <div className="sal-ai-relaxations" aria-label="Suggested filter relaxations">
              <p className="sal-ai-subheading">Relax one condition to find matches:</p>
              <ul className="sal-ai-relaxation-list">
                {response.relaxations.map((opt) => (
                  <li key={opt.id} className="sal-ai-relaxation-item">
                    <span>{opt.label}</span>
                    <button
                      type="button"
                      className="sal-btn sal-btn--primary"
                      onClick={() => onApplyRelaxation(opt)}
                    >
                      Apply
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
