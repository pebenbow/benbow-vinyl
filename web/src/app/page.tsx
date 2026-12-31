import { CatalogBrowser } from "@/components/catalog-browser";
import { getAlbums } from "@/lib/catalog";

export default async function Home() {
  const albums = await getAlbums();
  return <CatalogBrowser albums={albums} />;
}
