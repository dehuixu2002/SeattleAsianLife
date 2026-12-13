const directions: Record<string, string> = {
  northeast: "NE", northwest: "NW", southeast: "SE", southwest: "SW",
};

export function displayAddress(value?: string | null) {
  return value?.trim()
    .replace(/\b(northeast|northwest|southeast|southwest)\b/gi, word => directions[word.toLowerCase()] ?? word)
    .replace(/\bunit\s+([\da-z-]+)$/i, (_, unit: string) => "·\u00a0Unit\u00a0" + unit.toUpperCase());
}

/** Keep the municipal offset description in the selected facility's detail. */
export function bikeRackLabel(name: string) {
  const match = /^(.+?) 0*(\d+) BLOCK ([NSEW]) SIDE\b/.exec(name);
  if (!match) return name;
  const sides: Record<string, string> = { N: "north", S: "south", E: "east", W: "west" };
  const street = match[1]!.split(" ").map(word =>
    /^(?:N|S|E|W|NE|NW|SE|SW)$/.test(word) ? word : word.charAt(0) + word.slice(1).toLowerCase(),
  ).join(" ");
  return `${street} · ${match[2]} block, ${sides[match[3]!]} side`;
}
