from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

# Albums identified by hand from img/ (see README). Fields:
# photo, grid row, grid col, artist, title, year, label, catalog #, confidence, notes[, format[, composer]]
# Format is optional and defaults to "LP". Composer is optional (classical records); blank for pop.
rows=[
("IMG_5176",1,1,"Various Artists","Hootenanny '64",1963,"Columbia Special Products","","Medium","Compilation: Carolyn Hester, Bob Dylan, The Travellers, Halifax Three, Guitar Ramblers, Flatt & Scruggs, Pete Seeger, Johnny Cash, New Christy Minstrels"),
("IMG_5176",1,2,"Lead Belly","The Immortal Leadbelly",None,"Mount Vernon Music (MVM)","","Medium","Budget reissue label; 1960s pressing, year not legible"),
("IMG_5176",1,3,"Lead Belly, Big Bill Broonzy & Josh White","Three of a Kind",None,"Design Records","","Medium","'3 Top Stars of Folk Song – Original Recordings'; 1960s budget pressing"),
("IMG_5176",1,4,"Joan Baez","Joan Baez",1960,"Vanguard","VRS-9078","High","Debut album"),
("IMG_5176",1,5,"Joan Baez","Farewell, Angelina",1965,"Vanguard","VRS-9200","High",""),
("IMG_5176",2,1,"Joan Baez","The Best of Joan Baez",1963,"Squire","SQ-33001","High","Credits: Bill Wood & Ted Alevizos. Reissue of 1959 'Folksingers 'Round Harvard Square' (Veritas)"),
("IMG_5176",2,2,"The Limeliters","The Slightly Fabulous Limeliters",1961,"RCA Victor","LPM-2393","High","Recorded live"),
("IMG_5176",2,3,"The Kingston Trio","College Concert",1962,"Capitol","T-1658","High","Recorded live at UCLA"),
("IMG_5176",2,4,"The Kingston Trio","String Along",1960,"Capitol","T-1407","High",""),
("IMG_5176",2,5,"The Kingston Trio","At Large",1959,"Capitol","T-1199","High",""),
("IMG_5176",3,1,"The Kingston Trio","The Kingston Trio",1958,"Capitol","T-996","High","Debut album (includes 'Tom Dooley')"),
("IMG_5176",3,2,"The Kingston Trio","The Last Month of the Year",1960,"Capitol","T-1446","High","Christmas album"),
("IMG_5176",3,3,"The Kingston Trio","Sunny Side!",1963,"Capitol","T-1934","High",""),
("IMG_5176",3,4,"The Kingston Trio","...from the \"Hungry i\"",1959,"Capitol","T-1107","High","Recorded live in San Francisco"),
("IMG_5176",3,5,"The Kingston Trio","Time to Think",1963,"Capitol","T-2011","High",""),
("IMG_5177",1,1,"Richie Havens","Mixed Bag",1967,"Verve Forecast","FTS-3006","High","Catalog # visible on cover"),
("IMG_5177",1,2,"Ian & Sylvia","Greatest Hits!",1970,"Vanguard","VSD-5/6","High","","2-LP set"),
("IMG_5177",1,3,"Ian & Sylvia","The Best of Ian & Sylvia",1968,"Vanguard","VSD-79269","High",""),
("IMG_5177",1,4,"Various Artists","Folksong '65",1965,"Elektra","","Medium","Sampler: Tom Rush, Judy Collins, Phil Ochs, Tom Paxton, Paul Butterfield, Hamilton Camp, Kathy & Carol, Koerner Ray & Glover, Fred Neil, Dick Rosmini, Mark Spoelstra, Bruce Murdoch"),
("IMG_5177",1,5,"Eric Weissberg & Steve Mandell","Dueling Banjos from the Original Soundtrack of Deliverance",1973,"Warner Bros.","BS 2683","High",""),
("IMG_5177",2,1,"Harry Belafonte","Belafonte Returns to Carnegie Hall",1960,"RCA Victor","LOC-6007","High","2-LP set; with Odetta, Miriam Makeba, Chad Mitchell Trio. Catalog # visible on cover","2-LP set"),
("IMG_5177",2,2,"Josh White Jr.","The Josh White, Jr. Album",1968,"United Artists","UAS-66xx","Medium","Stereo; catalog # only partly legible on spine"),
("IMG_5177",2,3,"The Accidentals","...And Then There Were None",None,"","","Low","Label/year not visible in photo; check back cover"),
("IMG_5177",2,4,"Various Artists","Folk Songs and Instrumental Music of the Southern Mountains",None,"Murray Hill","927950","Medium","5-record box set; catalog # visible on cover","Box set"),
("IMG_5177",2,5,"Various Artists (Union Grove fiddlers)","\"I Remember Those Days... Way Back\"",None,"Union Grove Records","","Low","Old-time fiddle; Library of Congress no. on cover suggests early 1970s. Performer not legible"),
("IMG_5177",3,1,"Various Artists","American Folk Singers and Balladeers",1964,"The Classics Record Library","","Medium","Multi-LP box set (Book-of-the-Month Club)","Box set"),
("IMG_5177",3,2,"The Seldom Scene","The New Seldom Scene Album",1976,"Rebel","SLP-1561","High",""),
("IMG_5177",3,3,"The Seldom Scene","Live at the Cellar Door",1975,"Rebel","SLP-1547/48","High","2-LP set (cover shows 'Now Appearing The Seldom Scene')","2-LP set"),
("IMG_5177",3,4,"Kris Kristofferson","The Silver Tongued Devil and I",1971,"Monument","Z 30679","High",""),
("IMG_5177",3,5,"Carole King","Tapestry",1971,"Ode","SP 77009","High",""),
]


FORMATS = ["LP", "2-LP set", "Box set", "LaserDisc", "Other"]
CONFIDENCE = ["High", "Medium", "Low"]

# Spelling variants mapped to one standard name. Credits in brackets, e.g.
# "Original Soundtrack (Nino Rota)", are moved to Notes by normalize_artist().
ARTIST_ALIASES = {
    "Peter, Paul & Mary": "Peter, Paul and Mary",
    "Leadbelly": "Lead Belly",
    "Leadbelly / Big Bill Broonzy / Josh White": "Lead Belly, Big Bill Broonzy & Josh White",
    "Andre Kostelanetz / Ogden Nash": "Andre Kostelanetz & Ogden Nash",
    "James Galway and The Chieftains": "James Galway & The Chieftains",
    "Dave Brubeck": "The Dave Brubeck Quartet",
    "Original Sound Track": "Original Soundtrack",
    "Pointer Sisters": "The Pointer Sisters",
    "Jr. Walker & the All Stars": "Jr. Walker & The All Stars",
}


def normalize_artist(artist, notes):
    """Return (standard artist name, notes), moving bracketed credits into notes."""
    artist = (artist or "").strip()
    notes = notes or ""
    if artist.endswith(")") and " (" in artist:
        artist, credit = artist[:-1].split(" (", 1)
        credit = credit.removeprefix("with ")
        if credit not in notes:
            notes = f"Credits: {credit}. {notes}".strip()
    return ARTIST_ALIASES.get(artist, artist), notes


def _style_header(cells):
    for c in cells:
        c.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="305496")
        c.alignment = Alignment(vertical="center", horizontal="center", wrap_text=True)


def write_summary(wb, records):
    """Add a Summary sheet whose counts are COUNTIF formulas over the Albums sheet."""
    ws = wb.create_sheet("Summary")
    last = len(records) + 1
    # Exact-match SUMPRODUCT is used where values come from cells, because COUNTIF treats ? * ~ as wildcards.
    col = lambda c: f"Albums!${c}$2:${c}${last}"   # E artist, F composer, H format, L confidence, N album key
    f, bold = Font(name="Arial", size=10), Font(name="Arial", size=10, bold=True)
    title = Font(name="Arial", size=12, bold=True)
    r = 1

    def section(name, rows, hdr=("Item", "Count")):
        nonlocal r
        ws.cell(r, 1, name).font = title; r += 1
        for i, h in enumerate(hdr, 1): ws.cell(r, i, h)
        _style_header(ws[r][:len(hdr)]); r += 1
        for vals in rows:
            for i, v in enumerate(vals, 1):
                c = ws.cell(r, i, v); c.font = f
                c.alignment = Alignment(vertical="top", wrap_text=(i == len(hdr) and len(hdr) > 3))
                if i == 3 and len(hdr) > 3: c.number_format = "0"
            r += 1
        r += 1

    section("Totals", [
        ("Records (rows in Albums sheet)", f"=COUNTA({col('B')})"),
        ("Unique albums (artist + title + year)", f"=SUMPRODUCT(1/COUNTIF({col('N')},{col('N')}))"),
        ("Extra copies", f"=B3-B4"),
        ("Photos", len({rec[0] for rec in records})),
    ])
    section("By format", [(x, f'=COUNTIF({col("H")},"{x}")') for x in FORMATS])
    section("By ID confidence", [(x, f'=COUNTIF({col("L")},"{x}")') for x in CONFIDENCE])

    # Albums with more than one copy (same artist, title and year), with where each copy is.
    seen = {}
    for rec in records:
        seen.setdefault((rec[3], rec[4], rec[5]), []).append(f"{rec[0]} r{rec[1]}c{rec[2]}")
    multi = [(k, locs) for k, locs in sorted(seen.items(), key=lambda kv: str(kv[0])) if len(locs) > 1]
    start = r + 2
    section("Albums with more than one copy", [
        (a, t, y, f'=SUMPRODUCT(--({col("N")}=A{start + i}&"|"&B{start + i}&"|"&C{start + i}))', "; ".join(locs))
        for i, ((a, t, y), locs) in enumerate(multi)],
        hdr=("Artist", "Album Title", "Year", "Copies", "Where (photo, row, column)"))

    # Every artist, most albums first.
    counts = {}
    for rec in records:
        counts[rec[3]] = counts.get(rec[3], 0) + 1
    artists = sorted(counts, key=lambda a: (-counts[a], a.lower()))
    start = r + 2
    section("Albums by artist", [(a, f"=SUMPRODUCT(--({col('E')}=A{start + i}))") for i, a in enumerate(artists)],
            hdr=("Artist", "Albums"))

    # Every composer (classical records), most albums first.
    ccounts = {}
    for rec in records:
        if rec[11]:
            ccounts[rec[11]] = ccounts.get(rec[11], 0) + 1
    if ccounts:
        composers = sorted(ccounts, key=lambda a: (-ccounts[a], a.lower()))
        start = r + 2
        section("Albums by composer", [(a, f"=SUMPRODUCT(--({col('F')}=A{start + i}))") for i, a in enumerate(composers)],
                hdr=("Composer", "Albums"))

    ws.cell(r, 1, "All counts are formulas over the Albums sheet, so they update if you edit it. "
                  "The lists of artists, composers and multiple copies were generated by scripts/build_catalog.py "
                  "and do not add new rows by themselves: rerun the script after adding albums.").font = \
        Font(name="Arial", size=9, italic=True)
    for c, w in zip("ABCDE", [48, 44, 8, 10, 60]):
        ws.column_dimensions[c].width = w
    for row in ws.iter_rows(min_col=2, max_col=4):
        for c in row:
            if isinstance(c.value, str) and c.value.startswith("="):
                c.font = bold


def write_catalog(rows, out_path):
    """Write album rows (tuples in the order above) to a formatted .xlsx with a Summary sheet."""
    records = []
    for r in rows:
        r = list(r) + [None] * (12 - len(r))
        r[3], r[9] = normalize_artist(r[3], r[9])
        r[10] = r[10] or "LP"
        r[11] = r[11] or None
        records.append(r)

    wb = Workbook(); ws = wb.active; ws.title = "Albums"
    hdr = ["#", "Photo", "Grid Row", "Grid Col", "Artist", "Composer", "Album Title", "Format", "Year",
           "Label", "Catalog #", "ID Confidence", "Notes"]
    ws.append(hdr)
    for i, r in enumerate(records, 1):
        ws.append([i, *r[:4], r[11], r[4], r[10], *r[5:10]])
    f = Font(name="Arial", size=10)
    notes_col, conf_col, year_col, fmt_col = 13, 12, 9, 8
    for row in ws.iter_rows():
        for c in row:
            c.font = f; c.alignment = Alignment(vertical="top", wrap_text=c.column == notes_col)
    _style_header(ws[1])
    for r in range(2, ws.max_row + 1):
        ws.cell(r, year_col).number_format = "0"
        conf = ws.cell(r, conf_col).value
        if conf in ("Medium", "Low"):
            ws.cell(r, conf_col).fill = PatternFill("solid", fgColor={"Medium": "FFF2CC", "Low": "F8CBAD"}[conf])
        if ws.cell(r, fmt_col).value != "LP":
            ws.cell(r, fmt_col).font = Font(name="Arial", size=10, bold=True)
    for col, w in zip("ABCDEFGHIJKLM", [5, 11, 9, 9, 34, 24, 44, 11, 7, 26, 13, 13, 60]):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"
    # Hidden helper column: artist|title|year identifies an album for the Summary counts.
    ws.cell(1, 14, "Album Key (helper)")
    for r in range(2, len(records) + 2):
        ws.cell(r, 14, f'=E{r}&"|"&G{r}&"|"&I{r}').font = f
    ws.column_dimensions["N"].hidden = True
    # A plain AutoFilter rather than an Excel Table: the web app reads this file with exceljs,
    # which crashes on openpyxl-written tables.
    ws.auto_filter.ref = f"A1:M{len(records) + 1}"
    n = ws.max_row + 2
    notes = ["Notes:",
    "Grid Row/Col = position in the photo (Row 1 = top, Col 1 = left).",
    "Artist = who performs (for classical: orchestra, conductor or soloist). Composer is filled in for classical records only.",
    "Format: LP, 2-LP set, Box set, LaserDisc or Other. Anything other than a single LP is shown in bold.",
    "Year and Label are for the original release, identified from the cover. Your copy may be a later pressing: check the record label and back cover to confirm.",
    "Catalog # is filled in only where it is printed on the cover or is a well-known original issue number. Blank means not determined.",
    "ID Confidence: High = cover clearly matches a known release; Medium = artist/title certain, label or year inferred; Low = details not visible in the photo."]
    for i, s in enumerate(notes): ws.cell(n + i, 1, s).font = Font(name="Arial", size=9, italic=True, bold=(i == 0))

    write_summary(wb, records)
    wb.calculation.fullCalcOnLoad = True  # formulas have no cached values until Excel calculates them
    wb.save(out_path)
    return records


if __name__ == "__main__":
    # The full catalog is vinyl_catalog.xlsx, written by identify_albums.py.
    # This writes only the hand-entered albums from the first two photos.
    write_catalog(rows, Path(__file__).resolve().parent.parent / "vinyl_catalog_first30.xlsx")
