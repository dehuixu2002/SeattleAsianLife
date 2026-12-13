const directions: Record<string, string> = {
  northeast: "NE", northwest: "NW", southeast: "SE", southwest: "SW",
};

export function displayAddress(value?: string | null) {
  return value?.trim()
    .replace(/\b(northeast|northwest|southeast|southwest)\b/gi, word => directions[word.toLowerCase()] ?? word)
    .replace(/\bunit\s+([\da-z-]+)$/i, (_, unit: string) => "·\u00a0Unit\u00a0" + unit.toUpperCase());
}

export function PlaceIcon({ category }: { category: string }) {
  const art = {
    cafe: <><path d="M8 15h20v5a10 10 0 0 1-20 0z" fill="white"/><path d="M28 16h2a4 4 0 0 1 0 8h-3M7 32h24M15 11c-4-4 3-4 0-8M22 11c-4-4 3-4 0-8"/><path d="M12 19h12" strokeWidth="3"/></>,
    restaurant: <><path d="M5 19h30a15 13 0 0 1-30 0z" fill="white"/><path d="M14 33h12M8 24h24M17 18l14-14M23 18l13-9M9 15c0-5 8-5 8 0M13 15v3"/></>,
    grocery: <><path d="M7 14h26l-2 19H9z" fill="white"/><path d="M14 16V11a6 6 0 1 1 12 0v5M20 29c-6 0-7-5-7-7 5 0 7 3 7 7zm0 0q0-9 8-10-1 8-8 10"/></>,
    cultural: <><path d="M4 16Q15 13 20 5q5 8 16 11l-3 3H7z" fill="white"/><path d="M10 19v12m6-12v12m8-12v12m6-12v12M6 31h28M4 35h32M20 3v3"/></>,
  };
  return (
    <svg aria-hidden="true" className="sal-place-art" data-kind={category} viewBox="0 0 40 40"
      fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      {Object.hasOwn(art, category) ? art[category as keyof typeof art] : <circle cx="20" cy="20" r="9" />}
    </svg>
  );
}
