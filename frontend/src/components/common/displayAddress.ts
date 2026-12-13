const directions: Record<string, string> = {
  northeast: "NE", northwest: "NW", southeast: "SE", southwest: "SW",
};

export function displayAddress(value?: string | null) {
  return value?.trim()
    .replace(/\b(northeast|northwest|southeast|southwest)\b/gi, word => directions[word.toLowerCase()] ?? word)
    .replace(/\bunit\s+([\da-z-]+)$/i, (_, unit: string) => "·\u00a0Unit\u00a0" + unit.toUpperCase());
}
