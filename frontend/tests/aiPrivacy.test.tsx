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
