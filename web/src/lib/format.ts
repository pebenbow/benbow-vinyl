// Helpers shared by server pages and client components (catalog.ts is server-only).

const basePath = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

/** next/image doesn't add basePath to a string src, so static asset paths need it added by hand. */
export function asset(path: string): string {
  return `${basePath}${path}`;
}

/** Notes point at photo positions (e.g. "A second copy is in IMG_5190 (row 2, col 5)"), which mean
 *  nothing to visitors; the album page links other copies instead. Drop those sentences. */
export function publicNotes(notes: string | null): string | null {
  if (!notes) return null;
  const kept = notes
    .split(/(?<=\.)\s+|;\s+(?=[A-Z])/)
    .filter((s) => !/IMG_\d+/.test(s))
    .join(" ")
    .trim();
  return kept || null;
}

export function decadeOf(year: number | null): string | null {
  return year ? `${Math.floor(year / 10) * 10}s` : null;
}

export const isClassical = (a: { composer: string | null }) => !!a.composer;
