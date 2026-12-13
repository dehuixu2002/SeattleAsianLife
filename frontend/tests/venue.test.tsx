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
