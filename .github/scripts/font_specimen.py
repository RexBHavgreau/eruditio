#!/usr/bin/env python3
r"""Render a multi-page PDF specimen of a built font.

Usage:
    python .github/scripts/font_specimen.py --font fonts/otf/Eruditio-Regular.otf \
        --out preview/specimen.pdf [--label "PR #14 abc1234"] \
        [--collisions "MAM=qa/hebrew-bible" --collisions "UXLC=qa/hebrew-uxlc"] \
        [--bold-font fonts/otf/Eruditio-Bold.otf]

--bold-font appends the Latin, Greek and polytonic Greek pages of a second
(boldface) font to the same PDF, after the regular font's pages. Its Hebrew
pages are left out until the Hebrew consonants have been migrated to the Bold
master, and collision pages are always about the regular font.

--collisions adds a "Remaining collisions" page: the words a collision_check.py
run recorded (its --out folder, or the words.csv in it), each set at 20 pt and
12 pt, real overlaps first, then by frequency, at most 20 words in all.
Give it once per run; LABEL= names the run on the page. A run with no words
is listed as clean.

Text is shaped with HarfBuzz, so kerning and OpenType features (smcp, c2sc,
onum, zero, liga, dlig) behave as they would in an application. Glyph
outlines are drawn as vector paths, so the font does not need to be
installed on the machine that renders the PDF.
"""

import argparse
import csv
import sys
import unicodedata
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from reportlab.lib.pagesizes import landscape, letter
from reportlab.pdfgen import canvas

PAGE_W, PAGE_H = landscape(letter)
MARGIN = 40
LABEL_FONT = "Helvetica"

LATIN_UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
LATIN_LOWER = "abcdefghijklmnopqrstuvwxyz"
DIGITS = "0123456789"
PUNCT = "&?!.,:;’“”—()[]{}/@#%*«»§¶"
LATIN_ACCENTED = (
    "ÀÁÂÃÄÅÆÇÈÉÊË"
    "àáâãäåæçèéêë"
    "ŒœÑñÖöÜüß"
)
GREEK_UPPER = "".join(chr(c) for c in range(0x391, 0x3AA) if c != 0x3A2)
GREEK_LOWER = "".join(chr(c) for c in range(0x3B1, 0x3CA))

HEBREW_LETTERS = "".join(chr(c) for c in range(0x5D0, 0x5EB))
SAMPLES_HEBREW = [
    # Genesis 1:1-2 (unpointed)
    "בראשית ברא אלהים את השמים ואת הארץ והארץ היתה תהו ובהו וחשך על פני תהום",
    # Psalm 23:1, Exodus 20:2 (unpointed)
    "יהוה רעי לא אחסר אנכי יהוה אלהיך אשר הוצאתיך מארץ מצרים מבית עבדים",
    # Final forms in context
    "ך ם ן ף ץ  כך שלום מן אף ארץ",
]

# Pointed and cantillated verses. Every word was checked against the
# Miqra according to the Masorah (MAM) word list used by the collision check.
VERSES_HEBREW = [
    ("Genesis 1:1",
     "בְּרֵאשִׁ֖ית בָּרָ֣א אֱלֹהִ֑ים אֵ֥ת הַשָּׁמַ֖יִם וְאֵ֥ת הָאָֽרֶץ׃"),
    ("Genesis 1:2",
     "וְהָאָ֗רֶץ הָיְתָ֥ה תֹ֙הוּ֙ וָבֹ֔הוּ וְחֹ֖שֶׁךְ עַל־פְּנֵ֣י תְה֑וֹם "
     "וְר֣וּחַ אֱלֹהִ֔ים מְרַחֶ֖פֶת עַל־פְּנֵ֥י הַמָּֽיִם׃"),
    ("Genesis 1:3",
     "וַיֹּ֥אמֶר אֱלֹהִ֖ים יְהִ֣י א֑וֹר וַֽיְהִי־אֽוֹר׃"),
    ("Genesis 1:4",
     "וַיַּ֧רְא אֱלֹהִ֛ים אֶת־הָא֖וֹר כִּי־ט֑וֹב וַיַּבְדֵּ֣ל אֱלֹהִ֔ים "
     "בֵּ֥ין הָא֖וֹר וּבֵ֥ין הַחֹֽשֶׁךְ׃"),
    ("Genesis 1:5",
     "וַיִּקְרָ֨א אֱלֹהִ֤ים ׀ לָאוֹר֙ י֔וֹם וְלַחֹ֖שֶׁךְ קָ֣רָא לָ֑יְלָה "
     "וַֽיְהִי־עֶ֥רֶב וַֽיְהִי־בֹ֖קֶר י֥וֹם אֶחָֽד׃"),
    ("1 Chronicles 1:1-4",
     "אָדָ֥ם שֵׁ֖ת אֱנֽוֹשׁ׃ קֵינָ֥ן מַהֲלַלְאֵ֖ל יָֽרֶד׃ "
     "חֲנ֥וֹךְ מְתוּשֶׁ֖לַח לָֽמֶךְ׃ נֹ֖חַ שֵׁ֥ם חָ֥ם וָיָֽפֶת׃"),
    # From the Bomberg pages (Venice 1548): yetiv, segolta, zarqa, telisha gedola.
    ("1 Kings 2:3",
     "וְשָׁמַרְתָּ֞ אֶת־מִשְׁמֶ֣רֶת׀ יְהֹוָ֣ה אֱלֹהֶ֗יךָ לָלֶ֤כֶת בִּדְרָכָיו֙ לִשְׁמֹ֨ר חֻקֹּתָ֤יו מִצְוֺתָיו֙ וּמִשְׁפָּטָ֣יו וְעֵדְוֺתָ֔יו כַּכָּת֖וּב בְּתוֹרַ֣ת מֹשֶׁ֑ה לְמַ֣עַן תַּשְׂכִּ֗יל אֵ֚ת כׇּל־אֲשֶׁ֣ר תַּעֲשֶׂ֔ה וְאֵ֛ת כׇּל־אֲשֶׁ֥ר תִּפְנֶ֖ה שָֽׁם׃"),
    ("1 Kings 2:4",
     "לְמַ֩עַן֩ יָקִ֨ים יְהֹוָ֜ה אֶת־דְּבָר֗וֹ אֲשֶׁ֨ר דִּבֶּ֣ר עָלַי֮ לֵאמֹר֒ אִם־יִשְׁמְר֨וּ בָנֶ֜יךָ אֶת־דַּרְכָּ֗ם לָלֶ֤כֶת לְפָנַי֙ בֶּאֱמֶ֔ת בְּכׇל־לְבָבָ֖ם וּבְכׇל־נַפְשָׁ֑ם לֵאמֹ֕ר לֹֽא־יִכָּרֵ֤ת לְךָ֙ אִ֔ישׁ מֵעַ֖ל כִּסֵּ֥א יִשְׂרָאֵֽל׃"),
    ("1 Kings 2:5",
     "וְגַ֣ם אַתָּ֣ה יָדַ֡עְתָּ אֵת֩ אֲשֶׁר־עָ֨שָׂה לִ֜י יוֹאָ֣ב בֶּן־צְרוּיָ֗ה אֲשֶׁ֣ר עָשָׂ֣ה לִשְׁנֵֽי־שָׂרֵ֣י צִבְא֣וֹת יִ֠שְׂרָאֵ֠ל לְאַבְנֵ֨ר בֶּן־נֵ֜ר וְלַעֲמָשָׂ֤א בֶן־יֶ֙תֶר֙ וַיַּ֣הַרְגֵ֔ם וַיָּ֥שֶׂם דְּמֵֽי־מִלְחָמָ֖ה בְּשָׁלֹ֑ם וַיִּתֵּ֞ן דְּמֵ֣י מִלְחָמָ֗ה בַּחֲגֹֽרָתוֹ֙ אֲשֶׁ֣ר בְּמׇתְנָ֔יו וּֽבְנַעֲל֖וֹ אֲשֶׁ֥ר בְּרַגְלָֽיו׃"),
]

# Niqqud: (text, label). Shown on bet unless the point needs another letter.
NIQQUD_HEBREW = [
    ("\u05D1\u05B0", "sheva 05B0"), ("\u05D1\u05B1", "hataf segol 05B1"),
    ("\u05D1\u05B2", "hataf patah 05B2"), ("\u05D1\u05B3", "hataf qamats 05B3"),
    ("\u05D1\u05B4", "hiriq 05B4"), ("\u05D1\u05B5", "tsere 05B5"),
    ("\u05D1\u05B6", "segol 05B6"), ("\u05D1\u05B7", "patah 05B7"),
    ("\u05D1\u05B8", "qamats 05B8"), ("\u05D1\u05C7", "qamats qatan 05C7"),
    ("\u05D1\u05B9", "holam 05B9"), ("\u05D5\u05BA", "holam haser for vav 05BA"),
    ("\u05D1\u05BB", "qubuts 05BB"), ("\u05D1\u05BC", "dagesh 05BC"),
    ("\u05D5\u05BC", "shuruq 05D5 05BC"), ("\u05D1\u05BF", "rafe 05BF"),
    ("\u05E9\u05C1", "shin dot 05C1"), ("\u05E9\u05C2", "sin dot 05C2"),
    ("\u05E9\u05BC\u05C1\u05B8", "shin + dagesh + qamats"),
    ("\u05D1\u05B8\u05BD", "qamats + meteg 05BD"),
    ("\u05D1\u05C4", "upper dot 05C4"), ("\u05D1\u05C5", "lower dot 05C5"),
]

# Ta'amim (accents): (codepoint, name). Missing ones are skipped and reported.
TAAMIM_HEBREW = [
    (0x0591, "etnahta"), (0x0592, "segolta"), (0x0593, "shalshelet"),
    (0x0594, "zaqef qatan"), (0x0595, "zaqef gadol"), (0x0596, "tipeha"),
    (0x0597, "revia"), (0x0598, "zarqa"), (0x0599, "pashta"), (0x059A, "yetiv"),
    (0x059B, "tevir"), (0x059C, "geresh"), (0x059D, "geresh muqdam"),
    (0x059E, "gershayim"), (0x059F, "qarney para"), (0x05A0, "telisha gedola"),
    (0x05A1, "pazer"), (0x05A2, "atnah hafukh"), (0x05A3, "munah"),
    (0x05A4, "mahpakh"), (0x05A5, "merkha"), (0x05A6, "merkha kefula"),
    (0x05A7, "darga"), (0x05A8, "qadma"), (0x05A9, "telisha qetana"),
    (0x05AA, "yerah ben yomo"), (0x05AB, "ole"), (0x05AC, "iluy"),
    (0x05AD, "dehi"), (0x05AE, "zinor"), (0x05AF, "masora circle"),
    (0x05BD, "meteg / silluq"),
]

# Several marks under one letter, and below marks on letters with
# special placement (narrow letters, qof, final kaf).
STACKS_HEBREW = [
    ("\u05D1\u05B8\u0596", "qamats + tipeha"),
    ("\u05D1\u05B7\u05A5", "patah + merkha"),
    ("\u05D1\u05B0\u05A3", "sheva + munah"),
    ("\u05D1\u05B8\u05BD\u0591", "qamats + meteg + etnahta"),
    ("\u05D5\u05B8\u0596", "vav + qamats + tipeha"),
    ("\u05D9\u05B4\u05A3", "yod + hiriq + munah"),
    ("\u05E7\u05B8\u0596", "qof + qamats + tipeha"),
    ("\u05DA\u05B8\u0596", "final kaf + qamats + tipeha"),
    ("\u05D1\u05B9\u0597", "holam + revia"),
    ("\u05D1\u05BC\u05B8\u05A8", "dagesh + qamats + qadma"),
    ("\u05E9\u05C1\u05B8\u0599", "shin + qamats + pashta"),
]

PUNCT_HEBREW = [
    ("\u05D0\u05BE\u05D1", "maqaf 05BE"), ("\u05D0 \u05C0 \u05D1", "paseq 05C0"),
    ("\u05D0\u05C3", "sof pasuq 05C3"), ("\u05D0\u05F3", "geresh 05F3"),
    ("\u05D0\u05F4\u05D1", "gershayim 05F4"), ("\u05F0", "double vav 05F0"),
    ("\u05F1", "vav yod 05F1"), ("\u05F2", "double yod 05F2"),
    ("\u05C6", "nun hafukha 05C6"),
]

KERN_PAIRS = ["AV", "AT", "AY", "LT", "PA", "RV", "RT", "TA", "VA", "WA",
              "ΛΤ", "ΤΑ", "ΥΑ", "ΡΑ"]

SAMPLES_LATIN = [
    "Sphinx of black quartz, judge my vow. Pack my box with five dozen liquor jugs.",
    "The quick brown fox jumps over the lazy dog; Æneid, œuvre, naïve café.",
    "Racing Raven: RA RE RO RT RV RY — Rhetoric rewards reading 1234567890.",
]
SAMPLES_GREEK = [
    "ΑΒΓΔΕΖΗΘΙΚΛΜ "
    "ΝΞΟΠΡΣΤΥΦΧΨΩ "
    "αβγδεζηθικλμ "
    "νξοπρσςτυφχψω",
    "Πάντες οἱ ἄνθρωποι "
    "τοῦ εἰδέναι ὀρέγονται "
    "φύσει.",
]
SAMPLES_POLYTONIC = [
    # John 1:1
    "Ἐν ἀρχῇ ἦν ὁ λόγος, καὶ ὁ λόγος "
    "ἦν πρὸς τὸν θεόν, καὶ θεὸς ἦν ὁ λόγος.",
    # Iliad 1.1-2
    "Μῆνιν ἄειδε θεὰ Πηληϊάδεω Ἀχιλῆος "
    "οὐλομένην, ἣ μυρία Ἀχαιοῖς ἄλγε' ἔθηκε,",
    # Odyssey 1.1
    "ἄνδρα μοι ἔννεπε, Μοῦσα, πολύτροπον, "
    "ὃς μάλα πολλὰ πλάγχθη, ἐπεὶ Τροίης ἱερὸν πτολίεθρον ἔπερσεν.",
    # Capitals with breathings, accents and iota subscript / adscript
    "ἈἉἊἋἌἍἎἏ ἘἙἚἛἜἝ ἨἩἪἫἬἭἮἯ "
    "ἸἹἺἻἼἽἾἿ ὈὉὊὋὌὍ ὙὛὝὟ "
    "ὨὩὪὫὬὭὮὯ ᾼ ῌ ῼ",
    "ἀἁἂἃἄἅἆἇ ἐἑἒἓἔἕ ἠἡἢἣἤἥἦἧ "
    "ἰἱἲἳἴἵἶἷ ὀὁὂὃὄὅ ὐὑὒὓὔὕὖὗ "
    "ὠὡὢὣὤὥὦὧ ᾳ ῃ ῳ ᾶ ῆ ῖ ῦ ῶ",
]


class Specimen:
    def __init__(self, font_path, out_path, label, collisions=(), canvas_obj=None, hebrew=True):
        self.path = Path(font_path)
        self.tt = TTFont(self.path)
        self.gs = self.tt.getGlyphSet()
        self.cmap = self.tt.getBestCmap()
        self.upm = self.tt["head"].unitsPerEm
        self.hb_font = hb.Font(hb.Face(hb.Blob.from_file_path(str(self.path))))
        self.name = self.tt["name"].getDebugName(4) or self.path.stem
        self.label = label
        self.collisions = list(collisions)
        self.hebrew = hebrew
        self.shared = canvas_obj is not None   # continuing a PDF that already has pages
        self.c = canvas_obj or canvas.Canvas(str(out_path), pagesize=(PAGE_W, PAGE_H))
        if not self.shared:
            self.c.setTitle("%s specimen" % self.name)
        self.page_no = 0
        self.path_cache = {}
        self.missing = set()
        self.new_page()

    # -- page furniture ----------------------------------------------------
    def new_page(self, title=None):
        if self.page_no or self.shared:
            self.c.showPage()
        self.page_no += 1
        self.y = PAGE_H - MARGIN
        self.c.setFillGray(0.4)
        self.c.setFont(LABEL_FONT, 7.5)
        foot = "%s  |  %s  |  page %d" % (self.name, self.label, self.page_no)
        self.c.drawString(MARGIN, 22, foot)
        self.c.setFillGray(0)
        if title:
            self.heading(title)

    def heading(self, text):
        self.c.setFillGray(0.35)
        self.c.setFont(LABEL_FONT + "-Bold", 10)
        self.c.drawString(MARGIN, self.y - 8, text.upper())
        self.c.setStrokeGray(0.75)
        self.c.line(MARGIN, self.y - 13, PAGE_W - MARGIN, self.y - 13)
        self.c.setFillGray(0)
        self.y -= 22

    def note(self, text):
        self.c.setFillGray(0.45)
        self.c.setFont(LABEL_FONT, 7.5)
        self.c.drawString(MARGIN, self.y - 7, text)
        self.c.setFillGray(0)
        self.y -= 12

    def ensure(self, height, title=None):
        if self.y - height < MARGIN + 20:
            self.new_page(title)

    # -- glyph drawing -------------------------------------------------------
    def glyph_path(self, name):
        if name in self.path_cache:
            return self.path_cache[name]
        pen = DecomposingRecordingPen(self.gs)
        self.gs[name].draw(pen)
        self.path_cache[name] = pen.value
        return pen.value

    def draw_glyph(self, name, x, y, scale):
        p = self.c.beginPath()
        started = False
        cur = None
        for op, args in self.glyph_path(name):
            if op == "moveTo":
                cur = args[0]
                p.moveTo(x + cur[0] * scale, y + cur[1] * scale)
                started = True
            elif op == "lineTo":
                cur = args[0]
                p.lineTo(x + cur[0] * scale, y + cur[1] * scale)
            elif op == "curveTo":
                p.curveTo(*[v for pt in args for v in (x + pt[0] * scale, y + pt[1] * scale)])
                cur = args[-1]
            elif op == "qCurveTo":
                # Convert quadratic runs to cubic segments.
                pts = list(args)
                if pts[-1] is None:
                    pts = pts[:-1]
                start = cur
                offs, end = pts[:-1], pts[-1]
                for i, off in enumerate(offs):
                    nxt = end if i == len(offs) - 1 else (
                        (off[0] + offs[i + 1][0]) / 2, (off[1] + offs[i + 1][1]) / 2)
                    c1 = (start[0] + 2 / 3 * (off[0] - start[0]), start[1] + 2 / 3 * (off[1] - start[1]))
                    c2 = (nxt[0] + 2 / 3 * (off[0] - nxt[0]), nxt[1] + 2 / 3 * (off[1] - nxt[1]))
                    p.curveTo(x + c1[0] * scale, y + c1[1] * scale, x + c2[0] * scale,
                              y + c2[1] * scale, x + nxt[0] * scale, y + nxt[1] * scale)
                    start = nxt
                cur = end
            elif op in ("closePath", "endPath"):
                if started:
                    p.close()
                started = False
        self.c.drawPath(p, stroke=0, fill=1)

    def shape(self, text, features=None):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb_font, buf, features or {})
        out = []
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            out.append((self.hb_font.glyph_to_string(info.codepoint),
                        pos.x_advance, pos.x_offset, pos.y_offset))
        return out

    def note_missing(self, text):
        for ch in text:
            if ch.strip() and ord(ch) not in self.cmap:
                self.missing.add(ch)

    def text_width(self, text, size, features=None):
        return sum(a for _, a, _, _ in self.shape(text, features)) * size / self.upm

    def draw_run(self, text, x, y, size, features=None):
        scale = size / self.upm
        pen_x = x
        for name, adv, xo, yo in self.shape(text, features):
            self.draw_glyph(name, pen_x + xo * scale, y + yo * scale, scale)
            pen_x += adv * scale
        return pen_x

    def line(self, text, size, features=None, leading=1.25, label=None, rtl=False):
        """One shaped line, wrapped at word boundaries to the page width."""
        self.note_missing(text)
        avail = PAGE_W - 2 * MARGIN
        words, lines, cur = text.split(" "), [], ""
        for w in words:
            trial = (cur + " " + w).strip()
            if cur and self.text_width(trial, size, features) > avail:
                lines.append(cur)
                cur = w
            else:
                cur = trial
        lines.append(cur)
        if label:
            self.ensure(size * leading + 10)
            self.c.setFillGray(0.5)
            self.c.setFont(LABEL_FONT, 7)
            self.c.drawString(MARGIN, self.y - 6, label)
            self.c.setFillGray(0)
            self.y -= 9
        for ln in lines:
            self.ensure(size * leading)
            self.y -= size * 0.82
            x = MARGIN
            if rtl:
                x = PAGE_W - MARGIN - self.text_width(ln, size, features)
            self.draw_run(ln, x, self.y, size, features)
            self.y -= size * (leading - 0.82)

    def gap(self, h=8):
        self.y -= h

    # -- glyph grids -----------------------------------------------------------
    def grid(self, codepoints, size=34, cols=16, labels=True):
        cell_w = (PAGE_W - 2 * MARGIN) / cols
        cell_h = size * 1.55 + (10 if labels else 0)
        i = 0
        while i < len(codepoints):
            self.ensure(cell_h)
            row = codepoints[i:i + cols]
            base = self.y - size * 1.0
            for j, cp in enumerate(row):
                gname = self.cmap.get(cp)
                x0 = MARGIN + j * cell_w
                if gname is None:
                    self.missing.add(chr(cp))
                    continue
                adv = self.tt["hmtx"][gname][0] * size / self.upm
                self.draw_glyph(gname, x0 + (cell_w - adv) / 2, base, size / self.upm)
                if labels:
                    self.c.setFillGray(0.55)
                    self.c.setFont(LABEL_FONT, 5.5)
                    self.c.drawCentredString(x0 + cell_w / 2, base - size * 0.5 - 2,
                                             "%04X" % cp)
                    self.c.setFillGray(0)
            self.y -= cell_h
            i += cols

    def has_all(self, text):
        return all(ord(ch) in self.cmap for ch in text if ch.strip())

    def cells(self, items, size=40, cols=8):
        """Shaped strings centred in cells, with a small label under each.

        Items whose characters are not all in the font are left out; their
        labels are returned so the page can say what is missing.
        """
        shown = [(t, lab) for t, lab in items if self.has_all(t)]
        skipped = [lab for t, lab in items if not self.has_all(t)]
        cell_w = (PAGE_W - 2 * MARGIN) / cols
        cell_h = size * 1.75 + 12
        for i in range(0, len(shown), cols):
            self.ensure(cell_h)
            base = self.y - size * 1.15
            for j, (text, label) in enumerate(shown[i:i + cols]):
                x0 = MARGIN + j * cell_w
                w = self.text_width(text, size)
                self.draw_run(text, x0 + (cell_w - w) / 2, base, size)
                self.c.setFillGray(0.5)
                self.c.setFont(LABEL_FONT, 6)
                self.c.drawCentredString(x0 + cell_w / 2, base - size * 0.6 - 4, label)
                self.c.setFillGray(0)
            self.y -= cell_h
        return skipped

    def skipped_note(self, skipped):
        if not skipped:
            return
        text = "Not in the font yet: " + ", ".join(skipped) + "."
        avail = PAGE_W - 2 * MARGIN
        cur = ""
        for w in text.split(" "):
            trial = (cur + " " + w).strip()
            if cur and self.c.stringWidth(trial, LABEL_FONT, 7.5) > avail:
                self.note(cur)
                cur = w
            else:
                cur = trial
        self.note(cur)

    # -- pages -----------------------------------------------------------------
    def build(self, save=True):
        self.title_page()
        self.latin_page()
        self.greek_page()
        self.polytonic_pages()
        if self.hebrew:
            self.hebrew_page()
            self.hebrew_pointed_pages()
            self.collision_page()
        if save:
            self.c.save()
        if self.missing:
            sys.stderr.write("note: characters not in font: %s\n" % " ".join(
                "U+%04X" % ord(ch) for ch in sorted(self.missing)))

    def title_page(self):
        self.y -= 10
        self.c.setFont(LABEL_FONT + "-Bold", 9)
        self.c.setFillGray(0.4)
        self.c.drawString(MARGIN, self.y, "FONT PREVIEW")
        self.c.setFillGray(0)
        self.y -= 6
        self.line(self.name, 64, leading=1.1)
        self.gap(4)
        self.line("Abcdefghijklmnopqrstuvwxyz ABCDEFGHIJKLM", 30)
        self.line("Αβγδεζηθικλμ ΑΒΓΔΕΖΗΘΙΚΛΜ", 30)
        self.line("Ἀνδρα μοι ἔννεπε, Μοῦσα, πολύτροπον", 30)
        if self.hebrew and 0x5D0 in self.cmap:
            self.line("אבגדהוזחטיכךלמםנןסעפףצץקרשת", 30, rtl=True)
        self.gap(14)
        self.note("Built from the repository sources by the font-preview workflow. %s" % self.label)
        if self.hebrew:
            self.note("Pages: Latin | Greek | Polytonic Greek | Hebrew letters | "
                      "Hebrew with niqqud and ta'amim%s." % (
                          " | Remaining collisions" if self.collisions else ""))
        else:
            self.note("Pages: Latin | Greek | Polytonic Greek. Hebrew is not shown for this font yet: "
                      "its Hebrew glyphs are still the Regular outlines.")
        self.note("Rendered with HarfBuzz from the built OTF, so kerning and OpenType features are live.")
        self.glyph_count = len(self.tt.getGlyphOrder())
        self.note("Glyphs in font: %d" % self.glyph_count)

    def latin_page(self):
        self.new_page("Latin")
        self.line(LATIN_UPPER, 44)
        self.line(LATIN_LOWER, 44)
        self.line(DIGITS + "  " + PUNCT, 40)
        self.line(LATIN_ACCENTED, 36)
        self.gap(4)
        self.line("0123456789", 34, {"onum": True}, label="onum (oldstyle figures)")
        self.line("0123456789", 34, {"lnum": True}, label="lnum (lining figures)")
        self.line("KJV 1611, P46, 4QSam, 1 CORINTHIANS 13:4–7", 34, {"onum": True},
                  label="calt (lining figures beside capitals)")
        self.line("Small Capitals: Quick Brown Fox", 34, {"smcp": True, "c2sc": True},
                  label="smcp + c2sc")
        self.line("0 O 0", 30, {"zero": True, "lnum": True}, label="zero + lnum (slashed)")
        self.line("text¹²³ 1234567890", 30, {"sups": True}, label="sups (superior figures)")
        self.line("1/2 13/16", 30, {"frac": True}, label="frac")
        self.line("ACTS 1–2 «A» ¿QUÉ?", 30, {"case": True}, label="case (all capitals)")
        self.line("⸀a ⸂a b⸃ ⸄a b⸅ ⸆ ⸇ ⸈ ⸉a⸊ ⸋a⸌ ⸍ ⸢a⸣ ⸤a⸥ ⟦a⟧ ⟨a⟩ ⌈a⌉ ⌊a⌋ 𝔊 𝔐 𝔓 𝔖", 30, label="text-critical signs")
        self.line("Th ff fi fl ffi ffl", 30, {"liga": True, "dlig": True}, label="liga + dlig")
        self.gap(4)
        self.line("  ".join(KERN_PAIRS), 40, label="kerning pairs")
        self.gap(4)
        for s in SAMPLES_LATIN:
            self.line(s, 17)

    def greek_page(self):
        self.new_page("Greek")
        self.line(GREEK_UPPER, 44)
        self.line(GREEK_LOWER, 44)
        self.gap(4)
        self.line(" ".join("%s%s" % (a, b) for a, b in zip(GREEK_UPPER, GREEK_LOWER)), 30,
                  label="capital + lowercase")
        self.line("  ".join(["ΛΤ", "ΤΑ", "ΥΑ", "ΠΑ", "ΣΤ",
                             "ΞΟ", "ΩΤ", "ΘΑ", "ΡΑ", "ΦΑ"]),
                  40, label="Greek kerning pairs")
        self.gap(4)
        for s in SAMPLES_GREEK:
            self.line(s, 20)

    def hebrew_page(self):
        present = [cp for cp in range(0x5D0, 0x5EB) if cp in self.cmap]
        if len(present) < 22:
            return
        self.new_page("Hebrew — letters (right-to-left)")
        self.line(HEBREW_LETTERS, 44, rtl=True)
        self.gap(4)
        self.grid(present, size=40, cols=14)
        self.gap(4)
        for s in SAMPLES_HEBREW[:2]:
            self.line(s, 28, rtl=True)
            self.gap(2)
        self.line(SAMPLES_HEBREW[2], 34, rtl=True, label="final forms")

    def hebrew_pointed_pages(self):
        if sum(1 for cp in range(0x5D0, 0x5EB) if cp in self.cmap) < 22:
            return
        if not any(cp in self.cmap for cp in range(0x591, 0x5C8)):
            return
        self.new_page("Hebrew — pointed and cantillated text")
        for ref, text in VERSES_HEBREW[:3]:
            self.line(text, 30, rtl=True, leading=1.6, label=ref)
            self.gap(4)
        self.new_page("Hebrew — pointed and cantillated text (continued)")
        for ref, text in VERSES_HEBREW[3:6]:
            self.line(text, 24, rtl=True, leading=1.6, label=ref)
            self.gap(4)
        self.gap(4)
        self.line(VERSES_HEBREW[0][1], 54, rtl=True, leading=1.5,
                  label="Genesis 1:1, large")
        self.new_page("Hebrew — pointed and cantillated text (1 Kings 2:3–5)")
        for ref, text in VERSES_HEBREW[6:]:
            self.line(text, 26, rtl=True, leading=1.6, label=ref)
            self.gap(4)

        self.new_page("Hebrew — niqqud (vowel points and dots)")
        self.skipped_note(self.cells(NIQQUD_HEBREW, size=40, cols=8))
        self.gap(2)
        self.heading("Several marks on one letter")
        self.skipped_note(self.cells(STACKS_HEBREW, size=40, cols=8))

        self.new_page("Hebrew — ta'amim (cantillation marks)")
        items = [("\u05D1\u05B8" + chr(cp), "%s %04X" % (name, cp)) for cp, name in TAAMIM_HEBREW]
        self.skipped_note(self.cells(items, size=42, cols=8))
        self.gap(6)
        self.heading("Punctuation and ligatures")
        self.skipped_note(self.cells(PUNCT_HEBREW, size=42, cols=9))

        if 0x25CC in self.cmap:   # each mark on its own, held by the dotted circle
            self.new_page("Hebrew — marks on the dotted circle (U+25CC)")
            items = []
            for cp in range(0x0591, 0x05C8):
                if cp in (0x05BE, 0x05C0, 0x05C3, 0x05C6):   # maqaf, paseq, sof pasuq, nun hafukha
                    continue
                name = unicodedata.name(chr(cp), "")
                for pre in ("HEBREW POINT ", "HEBREW ACCENT ", "HEBREW MARK "):
                    name = name.replace(pre, "")
                name = {0x0592: "segolta"}.get(cp, name.lower())   # Unicode calls the accent "segol"
                items.append(("\u25CC" + chr(cp), "%s %04X" % (name, cp)))
            self.skipped_note(self.cells(items, size=40, cols=8))

        forms = [cp for cp in range(0xFB1D, 0xFB50) if cp in self.cmap]
        if forms:
            self.new_page("Hebrew — presentation forms (U+FB1D–U+FB4F)")
            self.grid(forms, size=40, cols=14)

    def collision_page(self, limit=20, sizes=(20, 12)):
        """The words collision_check.py runs recorded, each at every size in sizes."""
        if not self.collisions:
            return
        rows, clean = [], []
        for name, path in self.collisions:
            path = Path(path)
            if path.is_dir():
                path = path / "words.csv"
            if not path.exists():
                clean.append("%s (no report)" % name)
                continue
            with open(path, encoding="utf-8", newline="") as f:
                found = list(csv.DictReader(f))
            if not found:
                clean.append(name)
            for r in found:
                rows.append((r["kind"] != "overlap", -int(r["occurrences"] or 0), name, r))
        rows.sort(key=lambda t: t[:2])
        seen, shown = set(), []
        for _, _, name, r in rows:
            if r["word"] not in seen:
                seen.add(r["word"])
                shown.append((name, r))
        total = len(shown)
        shown = shown[:limit]
        self.new_page("Remaining collisions")
        if clean:
            self.note("No collisions recorded in: %s." % ", ".join(clean))
        if not shown:
            return
        self.note("%d word%s recorded%s; each is set at %s pt, real overlaps first, then by frequency." % (
            total, "" if total == 1 else "s", ", the first %d shown" % limit if total > limit else "",
            " and ".join(str(s) for s in sizes)))
        self.gap(4)

        def plain(text):   # Helvetica has no Hebrew or Greek: name those characters instead
            out = []
            for ch in text:
                if ord(ch) <= 0xFF:
                    out.append(ch)
                    continue
                name = unicodedata.name(ch, "U+%04X" % ord(ch)).lower()
                for word in ("hebrew letter ", "hebrew point ", "hebrew accent ", "hebrew mark ",
                             "greek small letter ", "greek capital letter ", "greek ", "combining "):
                    name = name.replace(word, "capital " if "capital" in word else "")
                out.append(name)
            return "".join(out)

        gap = 36
        for name, r in shown:
            words = [(r["word"], sz) for sz in sizes]
            height = sizes[0] * 2.1
            self.ensure(height, "Remaining collisions (continued)")
            base = self.y - sizes[0] * 1.35   # room for marks above the tallest letters
            n = int(r["occurrences"] or 0)
            self.c.setFillGray(0.5)
            self.c.setFont(LABEL_FONT, 7)
            self.c.drawString(MARGIN, base, "%s  |  %s  |  %s  |  %d occurrence%s" % (
                name, r["kind"], plain(r["situation"]), n, "" if n == 1 else "s"))
            self.c.setFillGray(0)
            x = PAGE_W - MARGIN   # right to left: largest size at the right margin
            for word, sz in words:
                self.note_missing(word)
                w = self.text_width(word, sz)
                self.draw_run(word, x - w, base, sz)
                x -= w + gap
            self.y -= height

    def polytonic_pages(self):
        self.new_page("Polytonic Greek — running text")
        for s in SAMPLES_POLYTONIC[:3]:
            self.line(s, 24)
            self.gap(2)
        self.gap(4)
        for s in SAMPLES_POLYTONIC[3:]:
            self.line(s, 28)
        # Accented capitals / lowercase as glyph grids.
        caps = [cp for cp in range(0x1F00, 0x2000)
                if cp in self.cmap and unicodedata.category(chr(cp)) == "Lu"]
        lows = [cp for cp in range(0x1F00, 0x2000)
                if cp in self.cmap and unicodedata.category(chr(cp)) == "Ll"]
        tonos = [cp for cp in (0x386, 0x388, 0x389, 0x38A, 0x38C, 0x38E, 0x38F, 0x3AA, 0x3AB,
                               0x3AC, 0x3AD, 0x3AE, 0x3AF, 0x3CC, 0x3CD, 0x3CE, 0x3CA, 0x3CB,
                               0x390, 0x3B0) if cp in self.cmap]
        self.new_page("Polytonic Greek — accented capitals (U+1F00–U+1FFF) and monotonic forms")
        self.grid(caps + tonos, size=34, cols=16)
        self.new_page("Polytonic Greek — accented lowercase (U+1F00–U+1FFF)")
        self.grid(lows, size=34, cols=16)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--font", required=True, help="the built font (.otf / .ttf)")
    ap.add_argument("--out", required=True, help="the PDF to write")
    ap.add_argument("--label", default="", help="text for the footer and title page, e.g. a PR and commit")
    ap.add_argument("--collisions", action="append", default=[], metavar="LABEL=PATH",
                    help="a collision_check.py --out folder (or its words.csv) whose words get "
                         "a page at 20 and 12 pt; repeat for several runs")
    ap.add_argument("--bold-font", default=None,
                    help="a built boldface font; its Latin and Greek pages are added after the regular ones")
    a = ap.parse_args()
    runs = []
    for item in a.collisions:
        name, sep, path = item.partition("=")
        runs.append((name, path) if sep else (Path(item).name, item))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    regular = Specimen(a.font, a.out, a.label, runs)
    regular.build(save=not a.bold_font)
    if a.bold_font:
        Specimen(a.bold_font, a.out, a.label, canvas_obj=regular.c, hebrew=False).build()
    print("wrote", a.out)


if __name__ == "__main__":
    main()
