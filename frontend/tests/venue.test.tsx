import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { OpeningHours } from "../src/components/details/OpeningHours";
import { bikeRackLabel } from "../src/components/common/displayAddress";

it("formats ordinary hours and preserves exception rules and overnight ranges", () => {
  const { rerender } = render(<OpeningHours value="Mo-Th 07:30-19:00; Fr 07:30-15:00" />);
  expect(screen.getByText("Mon–Thu")).toBeVisible();
  expect(screen.getByText("7:30 AM – 7:00 PM")).toBeVisible();
  expect(screen.getByText("7:30 AM – 3:00 PM")).toBeVisible();
  for (const rule of ["Mo 19:00-02:00", "Sa 10:00-16:00; PH off", "Tu 10:00-24:00"]) {
    rerender(<OpeningHours value={rule} />);
    expect(screen.getByText(rule)).toBeVisible();
  }
});

it("shortens only recognized rack location codes", () => {
  expect(bikeRackLabel("15TH AVE NE 0420 BLOCK W SIDE ( 120) 120 FT N/O NE 42ND ST"))
    .toBe("15th Ave NE · 420 block, west side");
  expect(bikeRackLabel("Library entrance")).toBe("Library entrance");
});

import { PlaceIcon } from "../src/components/common/PlaceIdentity";
import { FacilityDirections } from "../src/components/common/FacilityDirections";

it("uses full cuisine tokens while keeping mixed cafés recognizable", () => {
  const { container, rerender } = render(<PlaceIcon category="restaurant" cuisine="japanese;ramen" />);
  expect(container.querySelector("svg")).toHaveAttribute("data-kind", "ramen");
  rerender(<PlaceIcon category="restaurant" cuisine="not_sushi;vietnamese" />);
  expect(container.querySelector("svg")).toHaveAttribute("data-kind", "vietnamese");
  rerender(<PlaceIcon category="cafe" cuisine="coffee_shop;sushi" />);
  expect(container.querySelector("svg")).toHaveAttribute("data-kind", "cafe");
});

it("routes to each facility itself and avoids invalid coordinates", () => {
  const facility = { facility_id: "a", name: "Garage", source: "test", source_id: "1",
    latitude: 47.65, longitude: -122.31, distance_m: 40, facility_type: "parking_garage" as const };
  const { rerender } = render(<FacilityDirections facility={facility} />);
  const link = () => new URL(screen.getByRole("link", { name: "Get directions" }).getAttribute("href")!);
  expect(link().searchParams.get("destination")).toBe("47.65,-122.31");
  expect(link().searchParams.get("travelmode")).toBe("driving");
  rerender(<FacilityDirections facility={{ ...facility, facility_type: "bicycle_rack" }} />);
  expect(link().searchParams.get("travelmode")).toBe("bicycling");
  rerender(<FacilityDirections facility={{ ...facility, latitude: NaN }} />);
  expect(screen.queryByRole("link")).toBeNull();
});

import { evaluateOpeningHours } from "../src/utils/openingHours";

it("evaluates Seattle opening_hours across overnight, off days, and ambiguous holiday rules", () => {
  expect(evaluateOpeningHours("24/7", new Date("2026-12-14T10:00:00Z")).status).toBe("open");
  expect(evaluateOpeningHours("Mo-Su 11:00-21:00; PH off", new Date("2026-12-14T20:00:00Z")).status).toBe("unknown");
  expect(evaluateOpeningHours("We-Mo 11:00-20:00; Tu off", new Date("2026-12-15T20:00:00Z")).status).toBe("closed");
  // Dec 15 2026 09:30 UTC is Dec 15 01:30 AM PST (belongs to Mo 19:00-02:00 overnight window).
  expect(evaluateOpeningHours("Mo 19:00-02:00", new Date("2026-12-15T09:30:00Z")).status).toBe("open");
});
