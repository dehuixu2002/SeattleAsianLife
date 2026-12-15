export interface OpeningHoursEvaluation {
  status: "open" | "closed" | "unknown";
  closingSoon: boolean;
}

const DAY_INDEX: Record<string, number> = {
  Mo: 0,
  Tu: 1,
  We: 2,
  Th: 3,
  Fr: 4,
  Sa: 5,
  Su: 6,
};

const INTL_DAY_TO_INDEX: Record<string, number> = {
  Mon: 0,
  Tue: 1,
  Wed: 2,
  Thu: 3,
  Fri: 4,
  Sat: 5,
  Sun: 6,
};

const UNSUPPORTED_RE =
  /\b(?:PH|SH|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|sunrise|sunset|dawn|dusk|easter|week)\b|\+|"|\(|\)|\[|\]/i;
const DAY_PART_RE = /^(Mo|Tu|We|Th|Fr|Sa|Su)(?:-(Mo|Tu|We|Th|Fr|Sa|Su))?$/;
const TIME_SPAN_RE = /^([01]\d|2[0-4]):([0-5]\d)\s*-\s*([01]\d|2[0-4]):([0-5]\d)$/;

function toMinutes(h: string, m: string): number | null {
  const hour = Number(h);
  const minute = Number(m);
  if (hour === 24 && minute !== 0) return null;
  return hour * 60 + minute;
}

function expandDays(selector: string): number[] | null {
  const out: number[] = [];
  for (const rawPart of selector.split(",")) {
    const match = rawPart.trim().match(DAY_PART_RE);
    if (!match) return null;
    const start = DAY_INDEX[match[1]!]!;
    const end = match[2] ? DAY_INDEX[match[2]]! : start;
    let idx = start;
    for (let guard = 0; guard < 7; guard += 1) {
      if (!out.includes(idx)) out.push(idx);
      if (idx === end) break;
      idx = (idx + 1) % 7;
    }
  }
  return out;
}

function parseSpans(expr: string): Array<[number, number]> | null {
  const spans: Array<[number, number]> = [];
  for (const raw of expr.split(",")) {
    const match = raw.trim().match(TIME_SPAN_RE);
    if (!match) return null;
    const start = toMinutes(match[1]!, match[2]!);
    const end = toMinutes(match[3]!, match[4]!);
    if (start === null || end === null || start === end) return null;
    spans.push([start, end]);
  }
  return spans.length > 0 ? spans : null;
}

function buildSchedule(raw: string): Map<number, Array<[number, number]>> | null {
  const cleaned = raw.trim();
  if (!cleaned || UNSUPPORTED_RE.test(cleaned)) return null;
  const schedule = new Map<number, Array<[number, number]>>();
  for (const rawClause of cleaned.split(";")) {
    const clause = rawClause.trim();
    if (!clause) continue;
    const lower = clause.toLowerCase();
    if (lower === "off" || lower === "closed") {
      for (let d = 0; d < 7; d += 1) schedule.set(d, []);
      continue;
    }
    let days: number[] | null = null;
    let rhs = "";
    if (/^\d/.test(clause)) {
      days = [0, 1, 2, 3, 4, 5, 6];
      rhs = clause;
    } else {
      const m = clause.match(
        /^((?:Mo|Tu|We|Th|Fr|Sa|Su)(?:\s*[-,]\s*(?:Mo|Tu|We|Th|Fr|Sa|Su))*)\s+(.+)$/,
      );
      if (!m) return null;
      days = expandDays(m[1]!.replace(/\s+/g, ""));
      if (!days) return null;
      rhs = m[2]!.trim();
    }
    const rhsLower = rhs.toLowerCase();
    if (rhsLower === "off" || rhsLower === "closed") {
      for (const d of days) schedule.set(d, []);
    } else {
      const spans = parseSpans(rhs);
      if (!spans) return null;
      for (const d of days) schedule.set(d, spans);
    }
  }
  return schedule.size > 0 ? schedule : null;
}

function seattleClock(now: Date): { weekday: number; minute: number } {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/Los_Angeles",
    weekday: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).formatToParts(now);
  const byType = Object.fromEntries(parts.map((p) => [p.type, p.value]));
  const weekday = INTL_DAY_TO_INDEX[byType.weekday ?? "Mon"] ?? 0;
  const hour = Number(byType.hour ?? "0") % 24;
  const minute = Number(byType.minute ?? "0");
  return { weekday, minute: hour * 60 + minute };
}

export function evaluateOpeningHours(
  openingHours: string | null | undefined,
  now: Date = new Date(),
): OpeningHoursEvaluation {
  if (!openingHours) return { status: "unknown", closingSoon: false };
  const trimmed = openingHours.trim();
  if (!trimmed) return { status: "unknown", closingSoon: false };
  if (trimmed === "24/7") return { status: "open", closingSoon: false };

  const schedule = buildSchedule(trimmed);
  if (!schedule) return { status: "unknown", closingSoon: false };

  const { weekday, minute } = seattleClock(now);
  const yesterday = (weekday + 6) % 7;
  const prevSpans = schedule.get(yesterday);
  if (prevSpans) {
    for (const [start, end] of prevSpans) {
      if (end < start && minute < end) {
        return { status: "open", closingSoon: end - minute <= 45 };
      }
    }
  }
  const todaySpans = schedule.get(weekday);
  if (!todaySpans) return { status: "unknown", closingSoon: false };
  for (const [start, end] of todaySpans) {
    const effectiveEnd = end > start ? end : end + 1440;
    if (start <= minute && minute < effectiveEnd) {
      return { status: "open", closingSoon: effectiveEnd - minute <= 45 };
    }
  }
  return { status: "closed", closingSoon: false };
}
