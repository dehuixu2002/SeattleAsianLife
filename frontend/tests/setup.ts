import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

afterEach(() => {
  cleanup();
});

// Leaflet needs the SVG and resize APIs that jsdom omits.
Object.defineProperty(SVGSVGElement.prototype, "createSVGRect", { value: () => ({}) });
globalThis.ResizeObserver = class {
  observe() {}
  unobserve() {}
  disconnect() {}
};

window.scrollTo = () => {};
