import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { AiSearchPreview } from "../src/components/search/AiSearchPreview";

afterEach(() => { vi.unstubAllGlobals(); });

it("resolves two landmarks locally, including English UD and Chinese aliases", async () => {
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  const apply = vi.fn();
  const user = userEvent.setup();
  render(<AiSearchPreview connected onApply={apply} />);
  for (const question of [
    "I'm near UD and my friend is at UW Red Square. Which Vietnamese restaurant is closest?",
    "我在大学区，朋友在华大红场，去哪里吃越南菜最近？",
  ]) {
    await user.click(screen.getByRole("button", { name: /AI search/ }));
    fireEvent.change(screen.getByLabelText("Ask about Seattle"), { target: { value: question } });
    await user.click(screen.getByRole("button", { name: "Ask" }));
    expect(apply).toHaveBeenLastCalledWith(expect.objectContaining({
      cuisine: "vietnamese", category: "restaurant", limit: 5,
      starts: [expect.objectContaining({ id: "u-district" }), expect.objectContaining({ id: "uw-red-square" })],
    }));
  }
  expect(apply).toHaveBeenCalledTimes(2);
  expect(fetch).not.toHaveBeenCalled();
});

it.each([
  ["Sushi between Capitol Hill and UW", ["capitol-hill", "uw-red-square"]],
  ["Sushi between UW and Chinatown", ["uw-red-square", "chinatown-id"]],
  ["Sushi between UW HUB and U District", ["uw-hub", "u-district"]],
  ["Sushi near UW's HUB", ["uw-hub"]],
  ["Sushi near Odegaard on campus", ["uw-odegaard"]],
  ["Sushi near UW Paul G. Allen Center", ["uw-allen"]],
  ["Kid-friendly sushi near UW", ["uw-red-square"]],
  ["Sushi near UW between $10 and $20", ["uw-red-square"]],
] as const)("resolves the correct starting points for %s", (question, ids) => {
  const apply = vi.fn();
  render(<AiSearchPreview onApply={apply} />);
  fireEvent.click(screen.getByRole("button", { name: /AI search/ }));
  fireEvent.change(screen.getByLabelText("Ask about Seattle"), { target: { value: question } });
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
  expect(apply).toHaveBeenCalledWith(expect.objectContaining({
    starts: ids.map(id => expect.objectContaining({ id })),
  }));
});

it("requires confirmation per question and aborts the request on reset", async () => {
  const fetch = vi.fn<typeof globalThis.fetch>().mockImplementation(() => new Promise(() => {}));
  vi.stubGlobal("fetch", fetch);
  const user = userEvent.setup();
  const apply = vi.fn();
  const { rerender } = render(<AiSearchPreview key={1} connected onApply={apply} />);
  const toggle = () => user.click(screen.getByRole("button", { name: /AI search/ }));
  await toggle();
  const input = screen.getByLabelText("Ask about Seattle");
  await user.type(input, "Tea?{Enter}");
  await user.click(screen.getByText("Cancel"));
  expect(fetch).not.toHaveBeenCalled();
  await user.type(input, "{Enter}");
  await user.clear(input);
  expect(screen.queryByText("Send to OpenRouter")).toBeNull();
  await user.type(input, "Bubble tea?{Enter}");
  await user.click(screen.getByText("Send to OpenRouter"));
  expect(fetch).toHaveBeenCalledTimes(1);
  const init = fetch.mock.calls[0]?.[1];
  expect(JSON.parse(String(init?.body))).toEqual({question: "Bubble tea?"});
  rerender(<AiSearchPreview key={2} connected onApply={apply} />);
  expect(init?.signal?.aborted).toBe(true);
  await toggle();
  expect(screen.getByLabelText("Ask about Seattle")).toHaveValue("");
  expect(apply).not.toHaveBeenCalled();
});

it("resolves rich budget and open-now constraints locally in English and Chinese", async () => {
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  const apply = vi.fn();
  const user = userEvent.setup();
  render(<AiSearchPreview connected onApply={apply} />);

  await user.click(screen.getByRole("button", { name: /AI search/ }));
  fireEvent.change(screen.getByLabelText("Ask about Seattle"), {
    target: { value: "Find affordable Chinese food near UW under $20" },
  });
  await user.click(screen.getByRole("button", { name: "Ask" }));
  expect(apply).toHaveBeenLastCalledWith(expect.objectContaining({
    cuisine: "chinese",
    category: "restaurant",
    max_price: 20,
    origin_lat: 47.6559,
  }));

  await user.click(screen.getByRole("button", { name: /AI search/ }));
  fireEvent.change(screen.getByLabelText("Ask about Seattle"), {
    target: { value: "找一家现在营业的日料" },
  });
  await user.click(screen.getByRole("button", { name: "Ask" }));
  expect(apply).toHaveBeenLastCalledWith(expect.objectContaining({
    cuisine: "japanese",
    open_now: true,
  }));
  expect(fetch).not.toHaveBeenCalled();
});

it("preserves distance, verified parking, and open_now locally and after OpenRouter fallback", async () => {
  const fetch = vi.fn<typeof globalThis.fetch>().mockResolvedValue(
    Response.json({ intent: "sushi", field: "cuisine", near_uw: true }),
  );
  vi.stubGlobal("fetch", fetch);
  const apply = vi.fn();
  const user = userEvent.setup();
  render(<AiSearchPreview connected onApply={apply} />);

  await user.click(screen.getByRole("button", { name: /AI search/ }));
  fireEvent.change(screen.getByLabelText("Ask about Seattle"), {
    target: { value: "Sushi near UW within 1 km open now" },
  });
  await user.click(screen.getByRole("button", { name: "Ask" }));
  expect(apply).toHaveBeenLastCalledWith(expect.objectContaining({
    cuisine: "sushi",
    category: "restaurant",
    origin_lat: 47.6559,
    max_distance_m: 1000,
    open_now: true,
  }));
  expect(fetch).not.toHaveBeenCalled();

  await user.click(screen.getByRole("button", { name: /AI search/ }));
  fireEvent.change(screen.getByLabelText("Ask about Seattle"), {
    target: { value: "Korean food near UW with verified parking" },
  });
  await user.click(screen.getByRole("button", { name: "Ask" }));
  expect(apply).toHaveBeenLastCalledWith(expect.objectContaining({
    cuisine: "korean",
    category: "restaurant",
    origin_lat: 47.6559,
    required_facility: "verified_parking",
    include_restricted_parking: false,
  }));
  expect(fetch).not.toHaveBeenCalled();

  await user.click(screen.getByRole("button", { name: /AI search/ }));
  fireEvent.change(screen.getByLabelText("Ask about Seattle"), {
    target: { value: "找一家UW周边500米以内、现在营业、有自行车架的点心" },
  });
  await user.click(screen.getByRole("button", { name: "Ask" }));
  expect(apply).toHaveBeenLastCalledWith(expect.objectContaining({
    cuisine: "dim_sum",
    category: "restaurant",
    origin_lat: 47.6559,
    max_distance_m: 500,
    open_now: true,
    required_facility: "bicycle_parking",
  }));
  expect(fetch).not.toHaveBeenCalled();

  await user.click(screen.getByRole("button", { name: /AI search/ }));
  fireEvent.change(screen.getByLabelText("Ask about Seattle"), {
    target: { value: "Chef special near UW within 1 km open now with verified parking" },
  });
  await user.click(screen.getByRole("button", { name: "Ask" }));
  await user.click(screen.getByText("Send to OpenRouter"));
  expect(fetch).toHaveBeenCalledTimes(1);
  const applied = apply.mock.calls.at(-1)?.[0];
  expect(applied).toMatchObject({
    cuisine: "sushi",
    origin_lat: 47.6559,
    max_distance_m: 1000,
    open_now: true,
    required_facility: "verified_parking",
  });
  expect(applied?.limit).toBeUndefined();
});

it("prefers bicycle_parking for 'bike parking' and respects facility negation", async () => {
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  const apply = vi.fn();
  const user = userEvent.setup();
  render(<AiSearchPreview connected onApply={apply} />);

  await user.click(screen.getByRole("button", { name: /AI search/ }));
  fireEvent.change(screen.getByLabelText("Ask about Seattle"), {
    target: { value: "Korean food near UW with bike parking" },
  });
  await user.click(screen.getByRole("button", { name: "Ask" }));
  expect(apply).toHaveBeenLastCalledWith(expect.objectContaining({
    cuisine: "korean",
    category: "restaurant",
    origin_lat: 47.6559,
    required_facility: "bicycle_parking",
  }));

  await user.click(screen.getByRole("button", { name: /AI search/ }));
  fireEvent.change(screen.getByLabelText("Ask about Seattle"), {
    target: { value: "Korean food near UW, no parking needed" },
  });
  await user.click(screen.getByRole("button", { name: "Ask" }));
  const noParking = apply.mock.calls.at(-1)?.[0];
  expect(noParking).toMatchObject({
    cuisine: "korean",
    category: "restaurant",
    origin_lat: 47.6559,
  });
  expect(noParking?.required_facility).toBeUndefined();

  await user.click(screen.getByRole("button", { name: /AI search/ }));
  fireEvent.change(screen.getByLabelText("Ask about Seattle"), {
    target: { value: "华大附近韩国菜，不需要停车场" },
  });
  await user.click(screen.getByRole("button", { name: "Ask" }));
  expect(apply.mock.calls.at(-1)?.[0]?.required_facility).toBeUndefined();

  await user.click(screen.getByRole("button", { name: /AI search/ }));
  fireEvent.change(screen.getByLabelText("Ask about Seattle"), {
    target: { value: "Korean food near UW, no parking needed, with bike parking" },
  });
  await user.click(screen.getByRole("button", { name: "Ask" }));
  expect(apply.mock.calls.at(-1)?.[0]?.required_facility).toBe("bicycle_parking");

  await user.click(screen.getByRole("button", { name: /AI search/ }));
  fireEvent.change(screen.getByLabelText("Ask about Seattle"), {
    target: { value: "Chinatown 附近有什么中超" },
  });
  await user.click(screen.getByRole("button", { name: "Ask" }));
  expect(apply).toHaveBeenLastCalledWith(expect.objectContaining({
    category: "grocery",
    origin_lat: 47.5984,
  }));
  expect(fetch).not.toHaveBeenCalled();
});

it("keeps the selected point private, asks for missing origins and honors both meeting starts", async () => {
  const user = userEvent.setup();
  const apply = vi.fn();
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  const { rerender } = render(<AiSearchPreview connected onApply={apply} />);
  const toggle = () => user.click(screen.getByRole("button", { name: /AI search/ }));
  await toggle();
  await user.type(screen.getByLabelText("Ask about Seattle"), "Sushi within 1 km of me{Enter}");
  expect(screen.getByText(/Choose a starting point/)).toBeVisible();
  expect(apply).not.toHaveBeenCalled();
  rerender(<AiSearchPreview connected origin={[47.655123, -122.305123]} onApply={apply} />);
  await user.click(screen.getByRole("button", { name: "Ask" }));
  expect(apply.mock.calls.at(-1)?.[0]).toMatchObject({
    origin_lat: 47.655123, origin_lon: -122.305123, max_distance_m: 1000,
  });
  await toggle();
  fireEvent.change(screen.getByLabelText("Ask about Seattle"), {
    target: { value: "Vietnamese food between U District and UW" },
  });
  await user.click(screen.getByRole("button", { name: "Ask" }));
  expect(apply.mock.calls.at(-1)?.[0].starts).toHaveLength(2);
  expect(fetch).not.toHaveBeenCalled();
});

it("intersects facilities and distinguishes free, public, and explicitly restricted lots", async () => {
  const user = userEvent.setup();
  const apply = vi.fn();
  render(<AiSearchPreview onApply={apply} />);
  async function ask(value: string) {
    await user.click(screen.getByRole("button", { name: /AI search/ }));
    fireEvent.change(screen.getByLabelText("Ask about Seattle"), { target: { value } });
    await user.click(screen.getByRole("button", { name: "Ask" }));
    return apply.mock.calls.at(-1)?.[0];
  }
  expect(await ask("Sushi near UW with transit and bike racks")).toMatchObject({
    required_facility: "bicycle_parking", additional_facilities: ["transit"],
  });
  expect(await ask("Sushi near UW with bike racks and transit")).toMatchObject({
    required_facility: "bicycle_parking", additional_facilities: ["transit"],
  });
  for (const q of ["华大附近有免费停车场的韩餐", "Korean near UW with free public parking"]) {
    expect(await ask(q)).toMatchObject({
      required_facility: "verified_parking", include_restricted_parking: false, free_parking: true,
    });
  }
  for (const q of [
    "Sushi near UW including customer parking",
    "华大附近有停车场的寿司，包括顾客专用停车场",
  ]) {
    expect(await ask(q)).toMatchObject({
      required_facility: "verified_parking", include_restricted_parking: true,
    });
  }
  for (const q of [
    "Sushi near UW with parking, do not include customer parking",
    "Sushi near UW with parking but don't allow permit parking",
    "华大附近有停车场的寿司，不包括顾客专用停车场",
    "华大附近有停车场的寿司，不允许受限停车",
  ]) {
    expect(await ask(q)).toMatchObject({
      required_facility: "verified_parking", include_restricted_parking: false,
    });
  }
  await ask("Sushi near UW with guaranteed parking");
  expect(screen.getByText(/available parking spaces cannot be confirmed/)).toBeVisible();
});
