// Copies the cropped album covers (../img/covers/IMG_*.jpg, made by scripts/crop_covers.py)
// into public/covers so the static export serves them. Runs before `next dev` and `next build`.
import { copyFileSync, mkdirSync, readdirSync, rmSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const web = join(dirname(fileURLToPath(import.meta.url)), "..");
const src = join(web, "..", "img", "covers");
const dest = join(web, "public", "covers");

rmSync(dest, { recursive: true, force: true });
mkdirSync(dest, { recursive: true });
const files = readdirSync(src).filter((f) => /^IMG_.*\.jpg$/i.test(f));
for (const f of files) copyFileSync(join(src, f), join(dest, f));
console.log(`Copied ${files.length} covers to public/covers`);
