"""Identify the albums in grid photos with Claude, then write a catalog spreadsheet.

Usage:
    python scripts/identify_albums.py img/*.jpg [options]

Each photo is sent to Claude in one API request, and the albums come back as
structured JSON. Results are saved to data/<photo>.json so rerunning the script
does not pay for the same photo twice. Photos already in the hand-made catalog
(scripts/build_catalog.py) are skipped too, and their rows are copied into the
output. Use --force to send them anyway, and --dry-run to see what would be sent.

Optional: set DISCOGS_TOKEN to look up the original year, label and catalog
number on Discogs instead of relying on the model's memory.
"""

import argparse
import base64
import glob
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import anthropic
from PIL import Image

from build_catalog import FORMATS, rows as MANUAL_ROWS, write_catalog

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

# Models that accept the server-side refusal fallback (see README).
FALLBACK_MODELS = {"claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5",
                   "claude-fable-5-2", "claude-fable-5-1"}

ALBUM_SCHEMA = {
    "type": "object",
    "properties": {
        "albums": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "grid_row": {"type": "integer"},
                    "grid_col": {"type": "integer"},
                    "artist": {"type": "string"},
                    "composer": {"type": "string"},
                    "title": {"type": "string"},
                    "format": {"type": "string", "enum": FORMATS},
                    "year": {"type": "string"},
                    "label": {"type": "string"},
                    "catalog_number": {"type": "string"},
                    "confidence": {"type": "string", "enum": ["High", "Medium", "Low"]},
                    "notes": {"type": "string"},
                },
                "required": ["grid_row", "grid_col", "artist", "composer", "title", "format", "year", "label",
                             "catalog_number", "confidence", "notes"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["albums"],
    "additionalProperties": False,
}

PROMPT = """This photo shows vintage vinyl LP covers laid out in a grid of {rows} rows by {cols} columns.
Identify every album. Row 1 is the top row and column 1 is the leftmost column.
{tile_note}
For each album give:
- artist and title as printed on the cover ("Various Artists" for compilations)
- for classical records: artist is the performers (orchestra, conductor or soloist) and composer is the
  composer, with the work in the title; composer is an empty string for non-classical records
- format: LP, 2-LP set, Box set, LaserDisc (12-inch video disc in an LP-sized sleeve) or Other
- year and label of the ORIGINAL release
- catalog_number only if it is printed on the cover or you are confident of the original issue number
- confidence: High if the cover clearly matches a known release; Medium if artist and title are certain
  but the label or year is inferred or only partly legible; Low if key details are not visible
- notes: anything useful for a buyer (2-LP set, box set, compilation artists, live recording),
  and say which details you could not read

Use an empty string for any field you cannot determine. Do not guess catalog numbers."""

TILE_NOTE = ("The first image is the whole photo. The images after it are its four quadrants, "
             "overlapping, at full resolution: use them to read small text. Report each album once, "
             "with its position in the WHOLE photo.\n")


def encode_image(img):
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=90)
    return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                        "data": base64.standard_b64encode(buf.getvalue()).decode()}}


def quadrants(img, overlap=0.15):
    """Four overlapping quarter crops, so small text is sent at native resolution."""
    w, h = img.size
    cw, ch = int(w * (0.5 + overlap)), int(h * (0.5 + overlap))
    return [img.crop((x, y, x + cw, y + ch)) for y in (0, h - ch) for x in (0, w - cw)]


def identify(client, photo, args):
    img = Image.open(photo)
    content = [encode_image(img)]
    if args.tiles:
        content += [encode_image(q) for q in quadrants(img)]
    content.append({"type": "text", "text": PROMPT.format(
        rows=args.rows, cols=args.cols, tile_note=TILE_NOTE if args.tiles else "")})

    extra = {}
    if args.model in FALLBACK_MODELS:
        # If a safety check declines the request, the API retries it on a fallback model.
        extra = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}

    response = client.beta.messages.create(
        model=args.model,
        max_tokens=16000,
        output_config={"effort": args.effort,
                       "format": {"type": "json_schema", "schema": ALBUM_SCHEMA}},
        messages=[{"role": "user", "content": content}],
        **extra,
    )

    u = response.usage
    print(f"  {response.model}: {u.input_tokens:,} input + {u.output_tokens:,} output tokens")
    if response.stop_reason == "refusal":
        raise RuntimeError(f"request declined: {response.stop_details}")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("response was cut off at max_tokens")
    text = next(b.text for b in response.content if b.type == "text")
    albums = json.loads(text)["albums"]
    albums.sort(key=lambda a: (a["grid_row"], a["grid_col"]))
    return {"photo": photo.stem, "model": response.model,
            "usage": {"input_tokens": u.input_tokens, "output_tokens": u.output_tokens},
            "albums": albums}


def discogs_get(path, params, token):
    url = f"https://api.discogs.com/{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": f"Discogs token={token}",
                                               "User-Agent": "vinyl-catalog-script/0.1"})
    time.sleep(1.1)  # Discogs allows 60 authenticated requests per minute
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def discogs_lookup(album, token):
    """Find the album's master release and return its original year, label and catalog #."""
    params = {"type": "master", "release_title": album["title"]}
    if album["artist"] and not album["artist"].lower().startswith("various"):
        params["artist"] = album["artist"]
    results = discogs_get("database/search", params, token).get("results", [])
    if not results:
        return None
    master = discogs_get(f"masters/{results[0]['id']}", None, token)
    release = discogs_get(f"releases/{master['main_release']}", None, token)
    label = (release.get("labels") or [{}])[0]
    return {"year": str(master.get("year") or ""), "label": label.get("name", ""),
            "catalog_number": label.get("catno", ""), "url": master.get("uri", "")}


def enrich(albums, token):
    for a in albums:
        try:
            found = discogs_lookup(a, token)
        except Exception as e:  # a failed lookup shouldn't stop the run
            print(f"  Discogs lookup failed for {a['title']}: {e}")
            continue
        if not found:
            a["notes"] = (a["notes"] + " | Not found on Discogs").strip(" |")
            continue
        changed = [f"{k} was '{a[k]}'" for k in ("year", "label", "catalog_number")
                   if found[k] and a[k] and found[k] != a[k]]
        for k in ("year", "label", "catalog_number"):
            a[k] = found[k] or a[k]
        note = f"Discogs: {found['url']}" + (f" ({'; '.join(changed)})" if changed else "")
        a["notes"] = (a["notes"] + " | " + note).strip(" |")
        a["discogs"] = found


def estimate_tokens(photo, tiles):
    """Rough image input tokens (width x height / 750; images are scaled to fit 1568 px)."""
    w, h = Image.open(photo).size
    def est(w, h):
        scale = min(1.0, 1568 / max(w, h))
        return int(w * scale * h * scale / 750)
    total = est(w, h)
    if tiles:
        cw, ch = int(w * 0.65), int(h * 0.65)
        total += 4 * est(cw, ch)
    return total + 400  # prompt text


def to_rows(results):
    rows = []
    for res in results:
        for a in res["albums"]:
            year = int(a["year"]) if a["year"].isdigit() else None
            rows.append((res["photo"], a["grid_row"], a["grid_col"], a["artist"], a["title"],
                         year, a["label"], a["catalog_number"], a["confidence"], a["notes"],
                         a.get("format", "LP"), a.get("composer", "")))
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("photos", nargs="+", help="photo files or patterns such as img/*.jpg")
    p.add_argument("--model", default="claude-opus-5-5",
                   help="Claude model ID (default: claude-opus-5-5; claude-sonnet-5-5 and claude-haiku-5-5 cost less)")
    p.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"],
                   help="how hard the model thinks (default: medium)")
    p.add_argument("--tiles", action="store_true",
                   help="also send four full-resolution quadrants to help read small text (about 2-3x the input tokens)")
    p.add_argument("--rows", type=int, default=3)
    p.add_argument("--cols", type=int, default=5)
    p.add_argument("--force", action="store_true",
                   help="send photos even if they are in the hand-made catalog or have saved results")
    p.add_argument("--dry-run", action="store_true",
                   help="list which photos would be sent and their estimated input tokens, without calling the API")
    p.add_argument("--out", type=Path, default=ROOT / "vinyl_catalog.xlsx")
    args = p.parse_args()
    # PowerShell passes patterns through unexpanded, so expand them here.
    args.photos = [Path(f) for pat in args.photos for f in (sorted(glob.glob(pat)) or [pat])]
    missing = [str(f) for f in args.photos if not f.is_file()]
    if missing:
        sys.exit(f"Not found: {', '.join(missing)}")

    manual = {}
    for r in MANUAL_ROWS:
        manual.setdefault(r[0], []).append(r)

    # Decide what to do with each photo before spending anything.
    plan = []
    for photo in args.photos:
        cache = DATA_DIR / f"{photo.stem}.json"
        if args.force:
            plan.append((photo, "send"))
        elif photo.stem in manual:
            plan.append((photo, "manual"))
        elif cache.exists():
            plan.append((photo, "saved"))
        else:
            plan.append((photo, "send"))

    to_send = [ph for ph, action in plan if action == "send"]
    for photo, action in plan:
        print(f"{photo.name}: " + {"send": "will be sent to the API",
                                   "manual": "already in the hand-made catalog, skipping",
                                   "saved": "using saved results in data/"}[action])
    if args.dry_run:
        est = sum(estimate_tokens(ph, args.tiles) for ph in to_send)
        print(f"\nDry run: {len(to_send)} photo(s) would be sent, about {est:,} input tokens "
              "plus a few thousand output tokens each. Nothing was sent.")
        return

    client = anthropic.Anthropic() if to_send else None
    token = os.environ.get("DISCOGS_TOKEN")
    DATA_DIR.mkdir(exist_ok=True)
    rows, total_in, total_out = [], 0, 0
    no_credentials, skipped = False, []

    for photo, action in plan:
        cache = DATA_DIR / f"{photo.stem}.json"
        if action == "manual":
            rows += manual[photo.stem]
            continue
        if action == "saved":
            rows += to_rows([json.loads(cache.read_text(encoding="utf-8"))])
            continue
        if no_credentials:
            skipped.append(photo.name)
            continue
        print(f"{photo.name}: identifying...")
        try:
            res = identify(client, photo, args)
        except TypeError as e:
            # The SDK raises this before sending anything when no API key or sign-in is set up.
            if "authentication" not in str(e):
                raise
            print("  no API credentials found: skipping photos without saved results")
            no_credentials = True
            skipped.append(photo.name)
            continue
        except (anthropic.APIError, RuntimeError) as e:
            print(f"  failed: {e}", file=sys.stderr)
            continue
        total_in += res["usage"]["input_tokens"]
        total_out += res["usage"]["output_tokens"]
        expected = args.rows * args.cols
        if len(res["albums"]) != expected:
            print(f"  warning: found {len(res['albums'])} albums, expected {expected}")
        if token:
            print("  looking up details on Discogs...")
            enrich(res["albums"], token)
        cache.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
        rows += to_rows([res])

    if not rows:
        sys.exit("No results to write.")
    write_catalog(rows, args.out)
    print(f"\nWrote {len(rows)} albums to {args.out.name}")
    if total_in:
        print(f"Tokens used this run: {total_in:,} input + {total_out:,} output")
    if skipped:
        print(f"Not cataloged (no API credentials): {', '.join(skipped)}. "
              "Set ANTHROPIC_API_KEY or run `ant auth login`, or add data/<photo>.json by hand.")

if __name__ == "__main__":
    main()
