"use client";

import Image from "next/image";
import Link from "next/link";
import { useDeferredValue, useMemo, useState, useSyncExternalStore } from "react";
import type { Album } from "@/lib/catalog";
import { asset, decadeOf, isClassical } from "@/lib/format";

type KindFilter = "all" | "popular" | "classical";
type SortKey = "artist" | "title" | "year";
type ViewMode = "covers" | "list";

// The chosen view is remembered in localStorage. Server render (and first paint) uses covers.
const VIEW_KEY = "benbow-vinyl:view";
const viewListeners = new Set<() => void>();
const readView = (): ViewMode => (localStorage.getItem(VIEW_KEY) === "list" ? "list" : "covers");
const subscribeView = (cb: () => void) => {
  viewListeners.add(cb);
  window.addEventListener("storage", cb);
  return () => {
    viewListeners.delete(cb);
    window.removeEventListener("storage", cb);
  };
};
const setStoredView = (v: ViewMode) => {
  localStorage.setItem(VIEW_KEY, v);
  viewListeners.forEach((cb) => cb());
};

const normalize = (s: string) =>
  s.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();

// "The Kingston Trio" sorts under K, "A Song for You" under S.
const sortKey = (s: string) => normalize(s).replace(/^(the|a|an)\s+/, "").replace(/^["'(.]+/, "");

export function CatalogBrowser({ albums }: { albums: Album[] }) {
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState<KindFilter>("all");
  const [format, setFormat] = useState("");
  const [decade, setDecade] = useState("");
  const [sort, setSort] = useState<SortKey>("artist");
  const deferredQuery = useDeferredValue(query);
  const view = useSyncExternalStore(subscribeView, readView, () => "covers" as const);

  const formats = useMemo(() => uniqueSorted(albums.map((a) => a.format)), [albums]);
  const decades = useMemo(() => uniqueSorted(albums.map((a) => decadeOf(a.year))), [albums]);

  const keys = useMemo(
    () =>
      new Map(
        albums.map((a) => [
          a.id,
          {
            search: normalize([a.artist, a.composer, a.title, a.label, a.catalogNo].filter(Boolean).join(" ")),
            artist: sortKey(a.composer ?? a.artist), // the name shown on the card
            title: sortKey(a.title),
          },
        ]),
      ),
    [albums],
  );

  const visible = useMemo(() => {
    const q = normalize(deferredQuery.trim());
    const k = (a: Album) => keys.get(a.id)!;
    return albums
      .filter((a) => {
        if (kind === "classical" && !isClassical(a)) return false;
        if (kind === "popular" && isClassical(a)) return false;
        if (format && a.format !== format) return false;
        if (decade && decadeOf(a.year) !== decade) return false;
        if (q && !k(a).search.includes(q)) return false;
        return true;
      })
      .sort((a, b) => {
        if (sort === "year") return (a.year ?? 9999) - (b.year ?? 9999) || k(a).artist.localeCompare(k(b).artist);
        if (sort === "title") return k(a).title.localeCompare(k(b).title);
        return k(a).artist.localeCompare(k(b).artist) || (a.year ?? 9999) - (b.year ?? 9999);
      });
  }, [albums, keys, deferredQuery, kind, format, decade, sort]);

  const filtered = query || kind !== "all" || format || decade;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 md:flex-row md:items-end">
        <label className="flex-1">
          <span className="sr-only">Search</span>
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search artists, titles, composers, labels…"
            className="w-full rounded-md border border-border bg-card px-3 py-2 outline-none focus:border-accent focus:ring-2 focus:ring-accent/30"
          />
        </label>
        <div className="flex flex-wrap gap-3">
          <Segmented
            label="Kind"
            value={kind}
            onChange={setKind}
            options={[
              ["all", "All"],
              ["popular", "Popular"],
              ["classical", "Classical"],
            ]}
          />
          <Select label="Format" allLabel="All formats" value={format} onChange={setFormat} options={formats} />
          <Select label="Decade" allLabel="Any decade" value={decade} onChange={setDecade} options={decades} />
          <Select
            label="Sort"
            value={sort}
            onChange={(v) => setSort(v as SortKey)}
            options={["artist", "title", "year"]}
            labels={{ artist: "Sort: Artist", title: "Sort: Title", year: "Sort: Year" }}
          />
        </div>
      </div>

      <div className="flex items-center justify-between gap-3 text-sm text-muted">
        <p>
          {visible.length} of {albums.length} records
        </p>
        <div className="flex items-center gap-4">
          {filtered && (
            <button
              onClick={() => {
                setQuery("");
                setKind("all");
                setFormat("");
                setDecade("");
              }}
              className="underline hover:text-foreground"
            >
              Clear filters
            </button>
          )}
          <Segmented
            label="View"
            value={view}
            onChange={setStoredView}
            options={[
              ["covers", "Covers"],
              ["list", "List"],
            ]}
          />
        </div>
      </div>

      {visible.length === 0 ? (
        <p className="py-16 text-center text-muted">No records match.</p>
      ) : view === "covers" ? (
        <ul className="grid grid-cols-2 gap-x-4 gap-y-6 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
          {visible.map((a) => (
            <li key={a.id}>
              <AlbumCard album={a} />
            </li>
          ))}
        </ul>
      ) : (
        <AlbumTable albums={visible} sort={sort} onSort={setSort} />
      )}
    </div>
  );
}

function AlbumCard({ album }: { album: Album }) {
  return (
    <Link href={`/albums/${album.id}`} className="group block">
      <div className="relative aspect-square overflow-hidden rounded-sm bg-border shadow-sm transition group-hover:-translate-y-0.5 group-hover:shadow-lg">
        <Image
          src={asset(album.cover)}
          alt={`Cover of ${album.title}`}
          fill
          sizes="(min-width: 1024px) 220px, (min-width: 640px) 30vw, 45vw"
          className="object-cover"
        />
        {album.format !== "LP" && (
          <span className="absolute right-1.5 top-1.5 rounded-sm bg-black/70 px-1.5 py-0.5 text-[11px] font-medium text-white">
            {album.format}
          </span>
        )}
      </div>
      <p className="mt-2 line-clamp-2 text-sm font-medium leading-snug group-hover:text-accent">{album.title}</p>
      <p className="line-clamp-1 text-sm text-muted">
        {album.composer ?? album.artist}
        {album.year && <> · {album.year}</>}
      </p>
    </Link>
  );
}

function AlbumTable({ albums, sort, onSort }: { albums: Album[]; sort: SortKey; onSort: (s: SortKey) => void }) {
  const sortHeader = (key: SortKey, label: string, className = "") => (
    <th scope="col" aria-sort={sort === key ? "ascending" : "none"} className={`px-3 py-2 font-medium ${className}`}>
      <button onClick={() => onSort(key)} className={`hover:text-foreground ${sort === key ? "text-foreground" : ""}`}>
        {label}
        {sort === key && <span aria-hidden> ↓</span>}
      </button>
    </th>
  );
  return (
    <div className="overflow-x-auto rounded-md border border-border bg-card">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-border text-muted">
          <tr>
            <th scope="col" className="w-12 px-3 py-2">
              <span className="sr-only">Cover</span>
            </th>
            {sortHeader("artist", "Artist")}
            {sortHeader("title", "Title")}
            {sortHeader("year", "Year")}
            <th scope="col" className="hidden px-3 py-2 font-medium md:table-cell">Label</th>
            <th scope="col" className="hidden px-3 py-2 font-medium lg:table-cell">Catalog #</th>
            <th scope="col" className="hidden px-3 py-2 font-medium sm:table-cell">Format</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {albums.map((a) => (
            // The title link stretches over the whole row (after:inset-0), so any cell opens the album.
            <tr key={a.id} className="group relative cursor-pointer hover:bg-border/30">
              <td className="px-3 py-1.5">
                <div className="relative size-10 overflow-hidden rounded-sm bg-border">
                  <Image src={asset(a.cover)} alt="" fill sizes="40px" className="object-cover" />
                </div>
              </td>
              <td className="px-3 py-2">
                {a.composer ? (
                  <>
                    {a.composer}
                    <span className="block text-xs text-muted">{a.artist}</span>
                  </>
                ) : (
                  a.artist
                )}
              </td>
              <td className="px-3 py-2">
                <Link
                  href={`/albums/${a.id}`}
                  className="font-medium after:absolute after:inset-0 group-hover:text-accent group-hover:underline"
                >
                  {a.title}
                </Link>
              </td>
              <td className="px-3 py-2 tabular-nums">{a.year}</td>
              <td className="hidden px-3 py-2 md:table-cell">{a.label}</td>
              <td className="hidden px-3 py-2 whitespace-nowrap lg:table-cell">{a.catalogNo}</td>
              <td className="hidden px-3 py-2 whitespace-nowrap sm:table-cell">{a.format}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Segmented<T extends string>({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: T;
  onChange: (v: T) => void;
  options: [T, string][];
}) {
  return (
    <div role="radiogroup" aria-label={label} className="flex overflow-hidden rounded-md border border-border">
      {options.map(([v, text]) => (
        <button
          key={v}
          role="radio"
          aria-checked={value === v}
          onClick={() => onChange(v)}
          className={`px-3 py-2 text-sm ${value === v ? "bg-accent text-background" : "bg-card hover:bg-border/50"}`}
        >
          {text}
        </button>
      ))}
    </div>
  );
}

function Select({
  label,
  value,
  onChange,
  options,
  labels,
  allLabel,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  options: string[];
  labels?: Record<string, string>;
  /** Text for the empty "no filter" option; omit for selects that always have a value. */
  allLabel?: string;
}) {
  return (
    <label>
      <span className="sr-only">{label}</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="rounded-md border border-border bg-card px-3 py-2 text-sm"
      >
        {allLabel && <option value="">{allLabel}</option>}
        {options.map((o) => (
          <option key={o} value={o}>
            {labels?.[o] ?? o}
          </option>
        ))}
      </select>
    </label>
  );
}

function uniqueSorted(values: (string | null)[]): string[] {
  return [...new Set(values.filter((v): v is string => !!v))].sort((a, b) => a.localeCompare(b));
}
