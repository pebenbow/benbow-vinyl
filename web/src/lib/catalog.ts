// Build-time only: the site is a static export, so this runs during `next build`, never in the browser.
// The catalog's source of truth is ../vinyl_catalog.xlsx (sheet "Albums"), built by scripts/identify_albums.py.
import "server-only";
import path from "node:path";
import ExcelJS from "exceljs";
import { cache } from "react";

export type Album = {
  /** Stable ID from the photo and grid position, e.g. "5176-r1c1". Also the URL slug. */
  id: string;
  photo: string;
  row: number;
  col: number;
  artist: string;
  composer: string | null;
  title: string;
  format: string;
  year: number | null;
  label: string | null;
  catalogNo: string | null;
  confidence: string | null;
  notes: string | null;
  /** Path under public/, without basePath. */
  cover: string;
  /** IDs of other physical copies of the same release (same artist, title and year). */
  otherCopies: string[];
};

const WORKBOOK = path.join(process.cwd(), "..", "vinyl_catalog.xlsx");

// Columns are matched by header text, not position, so reordering columns in the workbook is safe.
const HEADERS = {
  photo: "Photo",
  row: "Grid Row",
  col: "Grid Col",
  artist: "Artist",
  composer: "Composer",
  title: "Album Title",
  format: "Format",
  year: "Year",
  label: "Label",
  catalogNo: "Catalog #",
  confidence: "ID Confidence",
  notes: "Notes",
} as const;

export const getAlbums = cache(async (): Promise<Album[]> => {
  const wb = new ExcelJS.Workbook();
  await wb.xlsx.readFile(WORKBOOK);
  const ws = wb.getWorksheet("Albums");
  if (!ws) throw new Error(`No "Albums" sheet in ${WORKBOOK}`);

  const colOf = new Map<string, number>();
  ws.getRow(1).eachCell((cell, n) => colOf.set(cell.text.trim(), n));
  for (const h of Object.values(HEADERS)) {
    if (!colOf.has(h)) throw new Error(`Column "${h}" not found in the Albums sheet`);
  }

  const albums: Album[] = [];
  ws.eachRow((row, n) => {
    if (n === 1) return;
    const get = (key: keyof typeof HEADERS) => row.getCell(colOf.get(HEADERS[key])!).text.trim() || null;
    const photo = get("photo");
    if (!photo || !/^IMG_\d+$/.test(photo)) return; // footnote rows below the table
    const r = Number(get("row"));
    const c = Number(get("col"));
    const year = Number(get("year"));
    albums.push({
      id: `${photo.replace("IMG_", "")}-r${r}c${c}`,
      photo,
      row: r,
      col: c,
      artist: get("artist") ?? "Unknown",
      composer: get("composer"),
      title: get("title") ?? "Untitled",
      format: get("format") ?? "LP",
      year: Number.isInteger(year) && year > 1000 ? year : null,
      label: get("label"),
      catalogNo: get("catalogNo"),
      confidence: get("confidence"),
      notes: get("notes"),
      cover: `/covers/${photo}_r${r}c${c}.jpg`,
      otherCopies: [],
    });
  });

  const byRelease = new Map<string, Album[]>();
  for (const a of albums) {
    const key = `${a.artist}|${a.title}|${a.year ?? ""}`.toLowerCase();
    byRelease.set(key, [...(byRelease.get(key) ?? []), a]);
  }
  for (const group of byRelease.values()) {
    for (const a of group) a.otherCopies = group.filter((b) => b !== a).map((b) => b.id);
  }

  const ids = new Set(albums.map((a) => a.id));
  if (ids.size !== albums.length) throw new Error("Two catalog rows share a photo and grid position");
  return albums;
});

export async function getAlbum(id: string): Promise<Album | null> {
  return (await getAlbums()).find((a) => a.id === id) ?? null;
}
