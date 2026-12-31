# benbow-vinyl

A prototype for cataloging the family's vintage vinyl collection so the albums can be sold or given away, plus a public website for browsing it (GitHub Pages).

## Contents

| Path | What it is |
|---|---|
| `img/` | Photos of the albums laid out on the floor, mostly in a 5 × 3 grid (15 per photo) |
| `img/covers/` | One cropped JPEG per album, `<photo>_r<row>c<col>.jpg`, made by `crop_covers.py` |
| `vinyl_catalog.xlsx` | **The full catalog**: an Albums sheet (one row per physical album) and a Summary sheet. Written by `identify_albums.py` |
| `vinyl_catalog_first30.xlsx` | Only the 30 hand-entered albums from the first two photos. Written by `build_catalog.py`; the same rows are in the full catalog |
| `scripts/build_catalog.py` | Holds the hand-entered albums from the first two photos, and the spreadsheet writer both scripts use (formatting, artist-name standardization, Summary sheet) |
| `scripts/identify_albums.py` | Identifies albums in photos with the Claude API and writes `vinyl_catalog.xlsx` |
| `scripts/crop_covers.py` | Crops each photo into individual covers |
| `web/` | The website (Next.js static export), built from `vinyl_catalog.xlsx` and `img/covers/` |
| `.github/workflows/deploy.yml` | Builds `web/` and deploys it to GitHub Pages on every push to `main` |
| `data/` | Saved API results, one JSON file per photo (created by `identify_albums.py`) |
| `requirements.txt` | Python packages the scripts need |

## Automated identification (`identify_albums.py`)

This script repeats the manual process without a chat session: one API request per photo.

### Setup

```
pip install -r requirements.txt
ant auth login        # or set ANTHROPIC_API_KEY
```

`ant auth login` signs in with a browser to a Claude Console account (separate from claude.ai). As an alternative, create an API key in the Console and set `ANTHROPIC_API_KEY`. **API calls are billed to that Console account.**

If you use Claude Code: should it warn that its own `/login` is expiring, run `/login` before continuing. Otherwise Claude Code might switch to the Console sign-in and bill the conversation there.

### Run

```
python scripts/identify_albums.py img/*.jpg --dry-run   # see what would be sent; free
python scripts/identify_albums.py img/*.jpg
```

You can also list specific photos, e.g. `img/IMG_5178.jpg img/IMG_5179.jpg`.

**Photos that are already cataloged are not sent again.** A photo is skipped if it appears in the hand-made catalog (`scripts/build_catalog.py`) or has saved results in `data/`. Its existing rows are copied into the output instead, so `img/*.jpg` produces the full catalog while only new photos cost anything. `--force` sends them anyway.

**Without API credentials, the script still runs.** Photos that would need the API are skipped and listed at the end, and the spreadsheet is built from everything already cataloged. Nothing is sent or billed.

What happens for each photo that is sent:

1. The photo is sent to Claude together with a prompt describing the grid (3 rows × 5 columns by default; change with `--rows` / `--cols`).
2. The reply is **structured output**: the API forces it to match a JSON schema (artist, composer, title, format, year, label, catalog #, confidence, notes per album), so no text parsing is needed.
3. The result is saved to `data/<photo>.json`, so later runs reuse it.
4. Optionally, the details are checked against Discogs (below).
5. Results for all listed photos (new, saved and hand-made) go into `vinyl_catalog.xlsx` (change with `--out`). **Rerunning overwrites it**, so make lasting corrections in `data/<photo>.json` or `scripts/build_catalog.py`, not in the spreadsheet.

Each run prints the tokens used per photo and in total.

### Options

| Option | Effect |
|---|---|
| `--model` | Default `claude-opus-5-5`. `claude-sonnet-5-5` and `claude-haiku-5-5` cost less but may misread more covers. Compare them on one photo before switching |
| `--effort` | `low` / `medium` (default) / `high` / `xhigh` / `max`. Higher means more thinking: more output tokens, sometimes better accuracy |
| `--tiles` | Also sends four overlapping quarter crops at full resolution so small text is easier to read. Adds roughly 5,000 input tokens per photo |
| `--dry-run` | List what each photo would do (send, skip, reuse) and estimate input tokens. Calls no API |
| `--force` | Send photos even if they are in the hand-made catalog or have saved results |

### Discogs lookup (optional)

The model's years, labels and catalog numbers come from its memory. For a second source:

1. Create a free Discogs account and generate a personal access token (Settings → Developers).
2. Set `DISCOGS_TOKEN` before running the script.

For each album the script searches Discogs for the **master release** (the original), then takes the year from it and the label and catalog # from its main release. Discogs values replace the model's. The Notes column links to the Discogs page and lists any values that changed, so you can check the match. Discogs allows 60 requests a minute and each album needs 3, so expect about 3–4 seconds per album.

### Token cost

These are estimates. The script prints the actual counts.

| Per photo | Tokens |
|---|---|
| Photo input (1734 × 1300, scaled by the API to fit 1568 px) | about 2,500–3,000 |
| With `--tiles` | about 8,000 |
| Output (15 albums of JSON plus the model's thinking) | a few thousand, varies with `--effort` |

At the prices listed in Anthropic's API documentation when this was written (Claude Opus 5.5: $4 per million input tokens, $20 per million output), a photo costs roughly 5 to 10 cents. Check current pricing before a large batch.

Compared with doing this in a Claude Code chat, the script avoids resending the whole conversation at each step, so the cost per photo is lower and predictable.

### Refusal fallback

On models that support it, requests opt into the API's server-side fallback (`fallbacks: "default"`): if a safety check wrongly declines a request, the API retries it on another model instead of failing. This is unlikely to trigger for album covers.

## How the first 30 albums were cataloged

The work had two separate parts. Only the second is automated.

### 1. Identifying the albums (manual, not scripted)

The albums were identified by Claude (an AI assistant) **looking at the photos**. No script does this step: nothing in this repo runs OCR, image recognition or a lookup service.

For each photo:

1. Read the cover text visible at full size (artist, title, label logos, catalog numbers).
2. Cropped and enlarged areas where the text was too small to read (label logos, catalog numbers printed along the top edge). This used Pillow, run one time. The crop code was not kept.
3. Matched each cover to a known release, using what Claude already knew about these records, to fill in the year, label and catalog number. **No online database (such as Discogs) was checked.**
4. Rated each identification:
   - **High:** the cover clearly matches a known release.
   - **Medium:** the artist and title are certain, but the label or year was inferred or only partly readable.
   - **Low:** the photo doesn't show the label or year.

### 2. Building the spreadsheet (scripted)

The results from step 1 are **typed directly into** the `rows` list in `scripts/build_catalog.py`. `identify_albums.py` copies them into the full catalog. Run on its own, `build_catalog.py` writes them to `vinyl_catalog_first30.xlsx` with openpyxl, which handles the formatting, the filter row, frozen headers, shading by confidence and the explanatory notes.

To regenerate the spreadsheet after editing the data:

```
pip install openpyxl
python scripts/build_catalog.py
```

Note: rerunning either script **overwrites** its spreadsheet. If you edit a spreadsheet by hand, make the same change in the source data or stop using the scripts.

## Spreadsheet columns

| Column | Meaning |
|---|---|
| Photo | Source image (`IMG_5176` or `IMG_5177`) |
| Grid Row / Grid Col | Position in the photo (Row 1 = top, Col 1 = left) |
| Artist | Who performs. For classical records: the orchestra, conductor or soloist ("Various Artists" for anthologies such as the Time-Life boxes) |
| Composer | Classical records only; blank for everything else |
| Album Title | As shown on the cover |
| Format | LP, 2-LP set, Box set, LaserDisc or Other. Anything other than a single LP is in bold |
| Year, Label | Original release. Your copy may be a later pressing |
| Catalog # | Only where it is printed on the cover or is a well-known original issue number. Blank means not determined |
| ID Confidence | High / Medium / Low (see above) |
| Notes | Credits, compilation artists, second copies, condition notes (handwriting, autographs), open questions |

### Artist names

Artist names are standardized when the spreadsheet is written (`normalize_artist()` in `scripts/build_catalog.py`), so sorting and counting by artist works:

- Spelling variants map to one name through `ARTIST_ALIASES`, e.g. "Peter, Paul & Mary" → "Peter, Paul and Mary". Add an entry there when a new variant turns up.
- Credits in brackets move to Notes, e.g. "Original Soundtrack (Nino Rota)" → artist "Original Soundtrack", note "Credits: Nino Rota".
- Collaborations use "&". Official names are kept as written ("KC and the Sunshine Band"; Brasil '66 and Brasil '77 stay separate).

## Summary sheet

| Section | What it shows |
|---|---|
| Totals | Records, unique albums, extra copies, photos |
| By format / By ID confidence | Counts of each value |
| Albums with more than one copy | Each duplicated album, its copy count and where each copy is in the photos |
| Albums by artist | Every artist, most albums first |
| Albums by composer | Every composer on a classical record, most albums first |

Two albums count as the same when artist, title **and year** match, so the two different Tom Rush albums both titled *Tom Rush* (1965 and 1970) are not treated as copies. This uses a hidden helper column (N, "Album Key") on the Albums sheet.

The counts are Excel formulas, so they update when the Albums sheet is edited. The lists themselves (which artists and duplicates appear) are written by the script, so rerun it after adding albums. Formulas are calculated when the file is opened in Excel; a previewer that doesn't calculate may show them blank.

## Cover images (`crop_covers.py`)

```
python scripts/crop_covers.py              # every photo
python scripts/crop_covers.py IMG_5197     # one photo
```

The covers lie on a patterned rug in slightly crooked rows, so a uniform grid doesn't fit. `LAYOUT` in the script gives each photo's rows as approximate boundaries in full-resolution pixels, read by eye from the photo. `OVERRIDES` gives exact boxes for covers that sit off their row. Each crop is trimmed by 1.5% per side so slivers of neighbouring covers don't show.

The script also writes contact sheets to `img/covers/_contact/` (git-ignored): each photo with the crop boxes and a 50 px coordinate grid drawn on it. Check those after cropping a new photo, and fix a bad cover by adding it to `OVERRIDES`.

Automatic edge detection is in the script (`USE_SNAP`) but switched off: on this rug it latched onto lines inside the covers.

**Adding a new photo:** catalog it as usual, add its rows to `LAYOUT`, run the script, check its contact sheet, then rebuild the catalog.

## Website (`web/`)

A static Next.js site, modelled on benbow-books but with no database: at build time it reads `vinyl_catalog.xlsx` (Albums sheet, columns matched by header text) and copies `img/covers/` into the export.

- **Home page:** every record as a cover grid or a list, with search (artist, title, composer, label, catalog number), Popular/Classical, format and decade filters, and sorting by artist, title or year.
- **Album pages:** `/albums/<photo>-r<row>c<col>/`, e.g. `/albums/5195-r2c3/`. They show the cover, details, notes and links to other copies. Note sentences that point at photo positions are hidden.
- **Theme:** light/dark, following the device until toggled.

```
cd web
npm install
npm run dev          # http://localhost:3000
npm run build        # static export to web/out
npm run preview      # serve web/out
npm run lint
npm run typecheck
```

**Deploying:** pushing to `main` runs `.github/workflows/deploy.yml`. One-time setup on GitHub: Settings → Pages → Source: **GitHub Actions**. The site is then at `https://<user>.github.io/benbow-vinyl/`.

**Updating the site:** change the catalog (rebuild `vinyl_catalog.xlsx` with `identify_albums.py`), crop any new photos, commit and push.

The spreadsheet uses a plain AutoFilter rather than an Excel Table, because exceljs (which the site uses to read it) crashes on tables written by openpyxl. Album IDs come from photo and grid position, so re-cropping keeps URLs stable, but moving an album to a different photo or position changes its URL.

## Known limitations / next steps

- **Verify before listing.** Years, labels and most catalog numbers were filled in by Claude from memory, not looked up. Check them against the record label, the back cover, or Discogs. A later pressing usually sells for less than the original.
- **Two albums still need details:** The Accidentals' *...And Then There Were None* (label and year) and the Union Grove *"I Remember Those Days... Way Back"* (performer and year). The back covers should answer these.
- **`data/IMG_5178.json`, `data/IMG_5179.json`, `data/IMG_5180.json`, `data/IMG_5181.json`, `data/IMG_5182.json`, `data/IMG_5183.json`, `data/IMG_5184.json`, `data/IMG_5185.json`, `data/IMG_5186.json`, `data/IMG_5187.json`, `data/IMG_5188.json`, `data/IMG_5189.json`, `data/IMG_5190.json`, `data/IMG_5191.json`, `data/IMG_5192.json`, `data/IMG_5193.json`, `data/IMG_5194.json`, `data/IMG_5195.json` and `data/IMG_5196.json` were entered by hand**, not returned by the API. Claude identified those photos in a Claude Code chat, because the API is billed separately from a Claude Pro plan. They use the API's result format, so the script reuses them like any saved result, and `vinyl_catalog.xlsx` holds all of them. One album in IMG_5179 (row 2, col 4, The Rascals' *See*) was identified by the owner.
- **The automated script has not been run yet.** No API credentials were set up when it was written. Its offline parts (image cropping, spreadsheet output, option handling) were tested. The API call and Discogs lookup were not. Run it on one photo first and compare with `vinyl_catalog.xlsx`.
- **Discogs matches can be wrong** for generic titles (e.g. *The Kingston Trio*) or compilations. Check the linked page.
- **Larger batches:** the Message Batches API is cheaper for big jobs that don't need results right away. The script doesn't use it yet.
- **Possible extra columns:** Condition (record and sleeve), Asking Price, Sell / Give Away, Recipient.
