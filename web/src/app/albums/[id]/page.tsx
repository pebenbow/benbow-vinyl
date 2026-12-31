import Image from "next/image";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getAlbum, getAlbums } from "@/lib/catalog";
import { asset, publicNotes } from "@/lib/format";

export async function generateStaticParams() {
  const albums = await getAlbums();
  return albums.map((a) => ({ id: a.id }));
}

// Static export: only IDs returned by generateStaticParams exist; anything else is a 404.
export const dynamicParams = false;

export async function generateMetadata({ params }: PageProps<"/albums/[id]">) {
  const album = await getAlbum((await params).id);
  return { title: album ? `${album.title} · ${album.composer ?? album.artist} · Benbow Vinyl` : "Benbow Vinyl" };
}

const CONFIDENCE: Record<string, string> = {
  High: "High: the cover clearly matches a known release",
  Medium: "Medium: artist and title are certain; label or year inferred",
  Low: "Low: details couldn't be read from the cover",
};

export default async function AlbumPage({ params }: PageProps<"/albums/[id]">) {
  const { id } = await params;
  const album = await getAlbum(id);
  if (!album) notFound();

  const all = await getAlbums();
  const copies = album.otherCopies.map((cid) => all.find((a) => a.id === cid)!);
  const notes = publicNotes(album.notes);

  const facts: [string, string | number | null][] = [
    ["Composer", album.composer],
    [album.composer ? "Performers" : "Artist", album.artist],
    ["Year", album.year],
    ["Label", album.label],
    ["Catalog #", album.catalogNo],
    ["Format", album.format],
    ["Copies", copies.length ? copies.length + 1 : null],
    ["Identification", album.confidence ? (CONFIDENCE[album.confidence] ?? album.confidence) : null],
  ];

  return (
    <div className="space-y-6">
      <Link href="/" className="text-sm text-muted hover:text-foreground">
        &larr; Back to catalog
      </Link>
      <article className="grid gap-8 md:grid-cols-[1fr_1fr]">
        <figure className="relative aspect-square w-full overflow-hidden rounded-sm bg-border shadow-md">
          <Image
            src={asset(album.cover)}
            alt={`Front cover of ${album.title}`}
            fill
            priority
            sizes="(min-width: 768px) 560px, 100vw"
            className="object-cover"
          />
        </figure>
        <div>
          <h1 className="font-display text-4xl leading-tight">{album.title}</h1>
          <p className="mt-2 text-lg text-muted">{album.composer ?? album.artist}</p>
          <dl className="mt-6 divide-y divide-border border-y border-border">
            {facts
              .filter(([, v]) => v !== null && v !== "")
              .map(([k, v]) => (
                <div key={k} className="flex justify-between gap-4 py-2 text-sm">
                  <dt className="shrink-0 text-muted">{k}</dt>
                  <dd className="text-right">{v}</dd>
                </div>
              ))}
          </dl>
          {notes && (
            <section className="mt-6">
              <h2 className="text-sm font-medium text-muted">Notes</h2>
              <p className="mt-1 text-sm leading-relaxed">{notes}</p>
            </section>
          )}
          {copies.length > 0 && (
            <section className="mt-6">
              <h2 className="text-sm font-medium text-muted">Other copies</h2>
              <ul className="mt-2 flex gap-3">
                {copies.map((c) => (
                  <li key={c.id}>
                    <Link href={`/albums/${c.id}`} className="relative block size-20 overflow-hidden rounded-sm bg-border">
                      <Image src={asset(c.cover)} alt={`Another copy of ${c.title}`} fill sizes="80px" className="object-cover" />
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      </article>
    </div>
  );
}
