import { GuideIcon } from "./GuideIcon";
import type { NearbyFacilityRecord } from "../../types";

const METRO_TERMS = "https://kingcounty.gov/en/dept/metro/rider-tools/mobile-and-web-apps#toc-transit-data-terms-of-use";
const SOUND_TRANSIT_TERMS = "https://www.soundtransit.org/help-contacts/business-information/open-transit-data-otd/transit-data-terms-use";

export function TransitCredit({ stops }: { stops: NearbyFacilityRecord[] }) {
  const hasMetro = stops.some((stop) => stop.source === "King County Metro");
  const hasSoundTransit = stops.some((stop) => stop.source === "Sound Transit");
  if (!hasMetro && !hasSoundTransit) return null;

  return (
    <div className="sal-data-credit">
      {hasMetro ? (
        <a href={METRO_TERMS}>
          Transit scheduling, geographic, and real-time data provided by permission of King County
        </a>
      ) : null}
      {hasSoundTransit ? <a href={SOUND_TRANSIT_TERMS}>Sound Transit data and terms</a> : null}
    </div>
  );
}

export function DataSources() {
  return (
    <footer className="sal-data-footer">
      <details className="sal-disclosure">
        <summary><GuideIcon name="sources" />Data sources</summary>
        <ul>
          <li><a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a> · Map, places and parking (ODbL)</li>
          <li><a href="https://data.kingcounty.gov/Health-Wellness/Food-Establishment-Inspection-Data/r878-4sxa">Public Health – Seattle &amp; King County</a> · Food inspections</li>
          <li><a href={METRO_TERMS}>King County Metro</a> and <a href={SOUND_TRANSIT_TERMS}>Sound Transit</a> · Transit stops and routes</li>
          <li><a href="https://data-seattlecitygis.opendata.arcgis.com/">City of Seattle / SDOT</a> · Bike racks and parking</li>
        </ul>
      </details>
    </footer>
  );
}
