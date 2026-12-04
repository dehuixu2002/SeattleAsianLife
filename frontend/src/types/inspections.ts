/**
 * Inspection contracts matching `src/SeattleAsianLife/models.py`.
 */

/** Implemented in Python (`ViolationRecord` in `models.py`). */
export interface ViolationRecord {
  violation_type: string | null;
  violation_description: string | null;
  violation_points: number | null;
}

/** Implemented in Python (`InspectionEvent` in `models.py`). */
export interface InspectionEvent {
  inspection_id: string;
  establishment_id: string;
  inspection_serial_num: string;
  business_name: string;
  inspection_date: string;
  inspection_result: string;
  violations: ViolationRecord[];
  source: string;
  address?: string | null;
  city?: string | null;
  zip_code?: string | null;
  inspection_type?: string | null;
  inspection_score?: number | null;
  grade?: string | null;
  inspection_closed_business?: string | null;
}

/** Implemented in Python (`InspectionStatus` in `models.py`). */
export type InspectionStatus =
  | "available"
  | "unavailable"
  | "uncertain"
  | "error";

/** Implemented in Python (`MatchStatus` in `models.py`). */
export type MatchStatus = "confirmed" | "uncertain" | "unmatched";

/** Implemented in Python (`InspectionHistoryResult` in `models.py`). */
export interface InspectionHistoryResult {
  place_id: string;
  status: InspectionStatus;
  match_status: MatchStatus;
  source: string;
  disclaimer: string;
  inspections: InspectionEvent[];
  /** Optional REST v1 extension. The Python history record does not require it. */
  latest_inspection?: InspectionEvent | null;
  establishment_id?: string | null;
  message?: string | null;
  error_detail?: string | null;
}

/** Implemented in Python (`InspectionSummary` in `models.py`). */
export interface InspectionSummary {
  place_id: string;
  status: InspectionStatus;
  match_status: MatchStatus;
  source: string;
  disclaimer: string;
  latest_inspection: InspectionEvent | null;
  establishment_id?: string | null;
  message?: string | null;
  error_detail?: string | null;
}
