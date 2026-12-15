import { useCallback, useState } from "react";

export interface SavedPlaceRef {
  place_id: string;
  name: string;
  category: string;
}

const FAVORITES_KEY = "sal_favorites_v1";

const MAX_RECENT = 6;

function getSafeStorage(): Storage | null {
  try {
    if (
      typeof window !== "undefined" &&
      window.localStorage &&
      typeof window.localStorage.getItem === "function" &&
      typeof window.localStorage.setItem === "function" &&
      typeof window.localStorage.removeItem === "function"
    ) {
      return window.localStorage;
    }
  } catch {
    return null;
  }
  return null;
}

function readStoredList(key: string): SavedPlaceRef[] {
  try {
    const storage = getSafeStorage();
    if (!storage) {
      return [];
    }
    const raw = storage.getItem(key);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(
      (item): item is SavedPlaceRef =>
        typeof item === "object" &&
        item !== null &&
        typeof (item as SavedPlaceRef).place_id === "string" &&
        typeof (item as SavedPlaceRef).name === "string" &&
        typeof (item as SavedPlaceRef).category === "string",
    );
  } catch {
    return [];
  }
}

function writeStoredList(key: string, items: SavedPlaceRef[]): void {
  try {
    const storage = getSafeStorage();
    if (!storage) {
      return;
    }
    if (items.length === 0) {
      storage.removeItem(key);
    } else {
      storage.setItem(key, JSON.stringify(items));
    }
  } catch {
    // Ignore storage quota or private-mode access errors cleanly.
  }
}

export function useLocalPlaceState(sample = false) {
  const key = sample ? "sal_demo_favorites_v1" : FAVORITES_KEY;
  const [favorites, setFavorites] = useState<SavedPlaceRef[]>(() =>
    readStoredList(key),
  );
  const [recentPlaces, setRecentPlaces] = useState<SavedPlaceRef[]>([]);

  const toggleFavorite = useCallback((place: SavedPlaceRef) => {
    setFavorites((prev) => {
      const exists = prev.some((item) => item.place_id === place.place_id);
      const next = exists
        ? prev.filter((item) => item.place_id !== place.place_id)
        : [place, ...prev];
      writeStoredList(key, next);
      return next;
    });
  }, [key]);

  const recordRecentPlace = useCallback((place: SavedPlaceRef) => {
    setRecentPlaces((prev) => {
      const filtered = prev.filter((item) => item.place_id !== place.place_id);
      const next = [place, ...filtered].slice(0, MAX_RECENT);
      return next;
    });
  }, []);

  const clearLocalData = useCallback(() => {
    setFavorites([]);
    setRecentPlaces([]);
    writeStoredList(key, []);
    if (!sample) writeStoredList("sal_recent_v1", []);
  }, [key, sample]);

  return {
    favorites,
    recentPlaces,
    toggleFavorite,
    recordRecentPlace,
    clearLocalData,
  };
}
