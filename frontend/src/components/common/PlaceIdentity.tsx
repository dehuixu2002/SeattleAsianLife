const styles = [
  ["boba", ["bubble_tea", "boba"]],
  ["dumplings", ["dim_sum", "dumplings", "dumpling"]],
  ["ramen", ["ramen"]],
  ["sushi", ["sushi"]],
  ["hotpot", ["hotpot", "hot_pot"]],
  ["chinese", ["chinese", "cantonese", "sichuan", "taiwanese"]],
  ["japanese", ["japanese", "teriyaki"]],
  ["vietnamese", ["vietnamese", "pho"]],
  ["thai", ["thai"]],
  ["korean", ["korean"]],
  ["indian", ["indian"]],
] as const;

function iconKind(category: string, cuisine?: string | null) {
  if (category === "market" || category === "homeware") return "grocery";
  if (category === "museum" || category === "community") return "cultural";
  const tokens = new Set(cuisine?.toLowerCase().split(";").map(token => token.trim()));
  if (category === "cafe") return tokens.has("bubble_tea") || tokens.has("boba") ? "boba" : category;
  if (category !== "restaurant") return category;
  return styles.find(([, aliases]) => aliases.some(token => tokens.has(token)))?.[0] ?? category;
}

export function PlaceIcon({ category, cuisine }: { category: string; cuisine?: string | null }) {
  const kind = iconKind(category, cuisine);
  const steam = <path d="M15 12c-5-4 4-5 0-9m8 9c-5-4 4-5 0-9" />;
  const bowl = <path d="M4 19h32Q33 32 20 32T4 19Zm10 15h12" fill="white" />;
  const dumpling = <><path d="M4 26Q7 9 20 9t16 17Q20 35 4 26Z" fill="white"/>
    <path d="M8 18l4 3m0-8 4 5m2-8 2 6m5-5-1 6m7-2-3 5M8 25q12 5 24 0"/></>;
  const nigiri = <><rect x="7" y="17" width="26" height="13" rx="6" fill="white"/>
    <path d="M4 21Q7 8 22 10q12 1 14 11Z" fill="#ffae93"/>
    <path d="M9 20l7-9m1 9 7-9m1 9 5-6M13 25h1m5 1h1m5-1h1"/></>;
  const art = {
    books: <path d="M4 8Q12 5 20 11Q28 5 36 8V32Q28 29 20 35Q12 29 4 32ZM20 11V35M8 14l7 2m10 0 7-2M8 20l7 2m10 0 7-2" fill="white"/>,
    stationery: <path d="M6 33L8 24L27 5L35 13L16 32Z M8 24L16 32M23 9L31 17M12 28L27 13M20 34H35" fill="#ffd195"/>,
    garden: <path d="M20 34V18Q7 19 5 6Q20 5 20 18M20 27Q20 11 36 11Q36 26 20 27M9 34Q20 29 31 34" fill="#a6d6a0"/>,
    bakery: <path d="M6 31Q1 21 9 14Q22 2 33 12Q40 19 32 27Q21 37 6 31ZM10 14L16 20M17 10L23 16M25 9L30 14" fill="#ffd195"/>,
    chinese: dumpling,
    dumplings: <>{steam}<ellipse cx="20" cy="20" rx="15" ry="6" fill="white"/>
      <path d="M5 20v9q15 10 30 0v-9M5 25q15 10 30 0M10 21q4-11 9 0m2 0q5-11 9 0"/></>,
    japanese: nigiri,
    sushi: nigiri,
    ramen: <>{bowl}<path d="M12 19V8h11v11M16 9v10m3-10v10M8 6l26-3M8 9l26-1M10 24h20"/></>,
    vietnamese: <>{steam}{bowl}<path d="M7 19q5-8 10 0 5-8 10 0M25 19Q24 9 35 8q0 10-10 11" fill="#a6d6a0"/>
      <path d="M12 24q4 3 8 0t8 0"/></>,
    thai: <><path d="M16 17Q16 4 26 4q0 11-10 13Q6 16 6 8q9 0 10 9Z" fill="#b6d99c"/>
      <path d="M32 11q0 16-26 20 11 5 25-5 8-7 1-15Z" fill="#ff9475"/><path d="M32 11q-3-3 1-7"/></>,
    korean: <>{bowl}<path d="M7 19q0-9 11-10 12-2 15 10M10 25h20" />
      <circle cx="20" cy="15" r="7" fill="white"/><circle cx="20" cy="15" r="3" fill="#ffc059"/></>,
    indian: <>{steam}<path d="M7 17h26q0 15-13 15T7 17Zm0 2q-8-5-5 2l6 4m25-6q8-5 5 2l-6 4" fill="white"/>
      <path d="M9 22h22m-19 4h16"/></>,
    hotpot: <>{steam}<path d="M5 18h30l-3 13H8Zm10 16h10M2 20h3m30 0h3" fill="white"/>
      <path d="M13 18v-4h14v4m-15 5h16m-12 4h8"/></>,
    boba: <><path d="M9 12h22l-3 23H12Z" fill="white"/><path d="M7 12h26M20 12l4-9h5M11 19h18"/>
      {[15,20,25].map(x => <circle key={x} cx={x} cy="30" r="1.4" fill="currentColor"/>)}
      <circle cx="18" cy="25" r="1.4"/><circle cx="23" cy="25" r="1.4"/></>,
    cafe: <><path d="M8 15h20v5a10 10 0 0 1-20 0z" fill="white"/><path d="M28 16h2a4 4 0 0 1 0 8h-3M7 32h24M15 11c-4-4 3-4 0-8M22 11c-4-4 3-4 0-8"/><path d="M12 19h12" strokeWidth="3"/></>,
    restaurant: <><path d="M5 19h30a15 13 0 0 1-30 0z" fill="white"/><path d="M14 33h12M8 24h24M17 18l14-14M23 18l13-9M9 15c0-5 8-5 8 0M13 15v3"/></>,
    grocery: <><path d="M7 14h26l-2 19H9z" fill="white"/><path d="M14 16V11a6 6 0 1 1 12 0v5M20 29c-6 0-7-5-7-7 5 0 7 3 7 7zm0 0q0-9 8-10-1 8-8 10"/></>,
    cultural: <><path d="M4 16Q15 13 20 5q5 8 16 11l-3 3H7z" fill="white"/><path d="M10 19v12m6-12v12m8-12v12m6-12v12M6 31h28M4 35h32M20 3v3"/></>,
  };
  return (
    <svg aria-hidden="true" className="sal-place-art" data-kind={kind} viewBox="0 0 40 40"
      fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      {Object.hasOwn(art, kind) ? art[kind as keyof typeof art] : <circle cx="20" cy="20" r="9" />}
    </svg>
  );
}
