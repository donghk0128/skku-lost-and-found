import type { PickedLocation } from "@/lib/location-picker";

export type LocationEntry = {
  id: string;
  locationId: string | null;
  name?: string;
  text: string;
  pin: PickedLocation | null;
};

export function locationEntryDisplayText(entry: LocationEntry): string {
  return [entry.name?.trim(), entry.text.trim()].filter(Boolean).join(" ");
}

export type PostLocationInput = {
  location_id: string | null;
  location_text: string | null;
  latitude: number | null;
  longitude: number | null;
};

/** Empty UI placeholders are not locations; preserve every other row in order. */
export function locationEntriesToPayload(
  entries: LocationEntry[],
): PostLocationInput[] {
  return entries
    .filter((row) => row.locationId || row.text.trim() || row.pin)
    .map((row) => ({
      location_id: row.locationId,
      location_text: row.text.trim() || null,
      latitude: row.pin ? Number(row.pin.latitude.toFixed(6)) : null,
      longitude: row.pin ? Number(row.pin.longitude.toFixed(6)) : null,
    }));
}

/** An empty array is authoritative; fall back only for a legacy API response. */
export function locationEntriesFromPost(post: {
  locations?: PostLocationInput[];
  location_text: string | null;
  latitude: number | null;
  longitude: number | null;
}): LocationEntry[] {
  const locations =
    post.locations ??
    (post.location_text !== null || post.latitude !== null ? [post] : []);
  return locations.map((location, index) => ({
    id: `saved-location-${index}`,
    locationId: "location_id" in location ? location.location_id : null,
    text: location.location_text ?? "",
    pin:
      location.latitude !== null && location.longitude !== null
        ? {
            address: location.location_text ?? "",
            latitude: location.latitude,
            longitude: location.longitude,
          }
        : null,
  }));
}

/** Commas and newlines are optional shortcuts; candidate alternatives are not split. */
export function locationEntriesFromText(
  text: string,
  locationIds: string[] = [],
): LocationEntry[] {
  const names = [
    ...new Set(
      text
        .split(/[,，\n]+/)
        .map((name) => name.trim())
        .filter(Boolean),
    ),
  ];
  return (names.length ? names : [""]).map((name, index) => ({
    id: `location-${index}`,
    locationId: locationIds[index] ?? null,
    text: name.slice(0, 255),
    pin: null,
  }));
}

export function locationEntriesFromAi(
  locations: { location_id: string; location_text: string | null }[],
  selectedLocationIds: string[],
  options: { id: string; name: string }[] = [],
): LocationEntry[] {
  const selected = new Set(selectedLocationIds);
  return locations
    .filter((location) => selected.has(location.location_id))
    .map((location, index) => ({
      id: `ai-location-${index}`,
      locationId: location.location_id,
      name: options.find((option) => option.id === location.location_id)?.name,
      text: location.location_text ?? "",
      pin: null,
    }));
}

/** Read frontend-only drafts when moving from AI chat to the manual editor. */
export function parseLocationEntries(serialized?: string): LocationEntry[] {
  if (!serialized) return [];
  try {
    const data: unknown = JSON.parse(serialized);
    if (!Array.isArray(data)) return [];
    return data
      .filter(
        (row): row is Record<string, unknown> =>
          Boolean(row) &&
          typeof row === "object" &&
          typeof row.text === "string",
      )
      .map((row, index) => {
        const value = row.pin;
        let pin: PickedLocation | null = null;
        if (
          value &&
          typeof value === "object" &&
          "latitude" in value &&
          "longitude" in value &&
          "address" in value &&
          typeof value.latitude === "number" &&
          Number.isFinite(value.latitude) &&
          Math.abs(value.latitude) <= 90 &&
          typeof value.longitude === "number" &&
          Number.isFinite(value.longitude) &&
          Math.abs(value.longitude) <= 180 &&
          typeof value.address === "string"
        ) {
          pin = {
            address: value.address,
            latitude: value.latitude,
            longitude: value.longitude,
          };
        }
        return {
          id: `restored-${index}`,
          locationId:
            typeof row.locationId === "string" ? row.locationId : null,
          name: typeof row.name === "string" ? row.name : undefined,
          text: String(row.text).slice(0, 255),
          pin,
        };
      });
  } catch {
    return [];
  }
}
