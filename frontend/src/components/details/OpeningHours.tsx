import { evaluateOpeningHours } from "../../utils/openingHours";
import { GuideIcon } from "../common/GuideIcon";

const days: Record<string, string> = {
  Mo: "Mon", Tu: "Tue", We: "Wed", Th: "Thu", Fr: "Fri", Sa: "Sat", Su: "Sun",
};

function time(value: string) {
  const hour = Number(value.slice(0, 2));
  return `${hour % 12 || 12}:${value.slice(3)} ${hour < 12 ? "AM" : "PM"}`;
}

export function OpeningHours({ value }: { value: string }) {
  const evaluation = evaluateOpeningHours(value);
  // Leave complex OSM rules intact, including holidays and exceptions.
  const rows = value.split(";").map(part => part.trim().match(
    /^(Mo|Tu|We|Th|Fr|Sa|Su)(?:-(Mo|Tu|We|Th|Fr|Sa|Su))?\s+([01]\d:[0-5]\d|2[0-3]:[0-5]\d)-([01]\d:[0-5]\d|2[0-3]:[0-5]\d)$/,
  ));
  return <div className="sal-info-line">
    <GuideIcon name="clock" />
    <div>
      <strong>
        Opening hours
        {evaluation.status === "open" ? (
          <span className={`sal-hours-badge ${evaluation.closingSoon ? "sal-hours-badge--soon" : "sal-hours-badge--open"}`}>
            {evaluation.closingSoon ? "Closing soon" : "Open now"}
          </span>
        ) : evaluation.status === "closed" ? (
          <span className="sal-hours-badge sal-hours-badge--closed">Closed now</span>
        ) : null}
      </strong>
      {rows.every(row => row && row[3]! < row[4]!) ? rows.map((row, i) =>
        <div key={i} className="sal-hours-row">
          <span>{days[row![1]!]}{row![2] && `–${days[row![2]]}`}</span>
          <span>{time(row![3]!)} – {time(row![4]!)}</span>
        </div>) : <div>{value === "24/7" ? "Open 24 hours, every day" : value}</div>}
    </div>
  </div>;
}
