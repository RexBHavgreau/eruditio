#!/usr/bin/env python3
"""ipa_roman.py - build the phonetic (IPA) letters, signs and accents of Eruditio Regular.

USAGE
    python3 ipa_roman.py [--write]
    python3 ipa_roman.py -h

    --write    change the master (default: only list what would be built)

CHEAT SHEET (from the repository root)
    python3 family/source/masters/glyphs/ipa/ipa_roman.py            list the characters
    python3 family/source/masters/glyphs/ipa/ipa_roman.py --write    build them in EruditioRegular.sfd

WHAT IT DOES
    References   where a letter is another one turned, joined or crossed, it refers to that letter and follows it.
    Parts        hooks and tails come from f, l, eng, n with tail and turned h.
    Drawn        the rest: curls, click bars, tone letters, small accents.
    Running it again replaces the same glyphs. The SFD is edited as text; FontForge never saves it.
"""
import argparse
import re
import sys
from math import hypot
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "smallcaps")]
import cyrillic_smallcaps as sc      # noqa: E402

MASTER = HERE.parent.parent / "EruditioRegular.sfd"
ID = (1, 0, 0, 1)


def P(text):
    """'M x y  l x y  c x y,x y,x y ...' -> one contour"""
    out, start = [], None
    for k, body in re.findall(r"([Mlc])([^Mlc]*)", text):
        v = [float(x) for x in re.findall(r"-?[\d.]+", body)]
        a = list(zip(v[::2], v[1::2]))
        if k == "M":
            start = a[0]
        else:
            out.append((k, a))
    if hypot(out[-1][1][-1][0] - start[0], out[-1][1][-1][1] - start[1]) > .01:
        out.append(("l", [start]))
    return clockwise(out)


def clockwise(c, yes=True):
    if (sc.area(c) < 0) == yes:
        return c
    end = [a[-1] for _, a in c]
    return [(k, a[-2::-1] + [end[i - 1]]) for i, (k, a) in reversed(list(enumerate(c)))]


def hole(text):
    return clockwise(P(text), False)


def box(x0, y0, x1, y1):
    return P(f"M{x0} {y0} l{x0} {y1} l{x1} {y1} l{x1} {y0}")


def shift(cs, dx, dy=0, sx=1):
    return sc.move(cs, lambda x, y: (x * sx + dx, y + dy))


def stroke(nodes, widths):
    """a line of even curve through [(x,y), (h1,h2,end), ...] with a width at each node"""
    pts = [nodes[0]] + [n[2] for n in nodes[1:]]

    def unit(a, b):
        d = hypot(b[0] - a[0], b[1] - a[1])
        return (b[0] - a[0]) / d, (b[1] - a[1]) / d
    tan = [unit(nodes[0], nodes[1][0])] + [unit(n[1], n[2]) for n in nodes[1:]]

    def side(s):
        at = [(p[0] - t[1] * w / 2 * s, p[1] + t[0] * w / 2 * s) for p, t, w in zip(pts, tan, widths)]
        segs = []
        for i, n in enumerate(nodes[1:]):
            a, b, a2, b2 = pts[i], pts[i + 1], at[i], at[i + 1]
            f = hypot(b2[0] - a2[0], b2[1] - a2[1]) / hypot(b[0] - a[0], b[1] - a[1])
            segs.append(("c", [(a2[0] + (n[0][0] - a[0]) * f, a2[1] + (n[0][1] - a[1]) * f),
                               (b2[0] + (n[1][0] - b[0]) * f, b2[1] + (n[1][1] - b[1]) * f), b2]))
        return at, segs
    (la, ls), (ra, rs) = side(1), side(-1)
    back = [("c", [a[1], a[0], ra[i]]) for i, (_, a) in reversed(list(enumerate(rs)))]
    return clockwise(ls + [("l", [ra[-1]])] + back + [("l", [la[0]])])


# ---- parts; x is measured from the left side of a stem 77 wide ----
def tail(x, y=100):
    """hook of a retroflex letter, down from y and round to the right: from the stem's right side to its left"""
    a = lambda *v: " ".join(f"{x + p} {q}," for p, q in v)[:-1]        # noqa: E731
    return (f"l{x + 77} {y} l{x + 77} 46 c{a((77, -39), (94, -108), (115, -142))} c{a((136, -176), (158, -195), (174, -203))}"
            f" l{x + 186} -209 c{a((187, -210), (187, -213), (185, -216))} c{a((182, -223), (178, -228), (173, -231))}"
            f" c{a((130, -215), (72, -172), (39, -120))} c{a((13, -79), (0, -17), (0, 68))} l{x} {y}")


def hook(x, dy=0, s=.84):
    """f's top on a stem, from the stem's left side to its right"""
    a = lambda *v: " ".join(f"{x + p * (s if p > 77 else 1)} {q + dy}," for p, q in v)[:-1]        # noqa: E731
    return (f"l{x} {438 + dy} c{a((0, 578), (110, 695), (212, 695))} c{a((258, 695), (290, 682), (304, 656))}"
            f" c{a((304, 614), (292, 593), (268, 593))} c{a((239, 593), (224, 656), (184, 656))} c{a((122, 656), (77, 572), (77, 475))}")


def rise(x):
    """l's top on a stem, from the stem's right side to its left"""
    a = lambda *v: " ".join(f"{x + p} {q}," for p, q in v)[:-1]        # noqa: E731
    return (f"l{x + 77} 591 c{a((77, 628), (81, 657), (88, 678))} c{a((87, 685), (80, 694), (75, 694))} l{x + 73} 694 l{x + 63} 688"
            f" c{a((48, 679), (14, 665), (-66, 656))} c{a((-70, 656), (-72, 651), (-72, 640))} c{a((-72, 633), (-70, 629), (-66, 629))}"
            f" l{x - 57} 629 c{a((-26, 629), (-9, 624), (-6, 613))} c{a((-2, 593), (0, 572), (0, 549))}")


H_STEM = "M20 -3 l129 2 l236 -3 c239 4,237 26,233 26 c220 26,176 37,173 46 c168 67,165 96,165 135 l165 312 c165 336,214 377,254 377 c325 377,358 345,358 222"
H_ARCH = "c435 375,399 438,310 438 c261 438,199 402,170 370 c169 369,168 368,167 368 c166 368,165 369,165 372 l165 475"
H_FOOT = "l88 115 c88 88,86 65,81 46 c78 37,36 26,20 26 c17 26,16 22,16 14 c16 5,17 0,20 -3"
B_BOWL = ("M233 -6 c346 -6,459 106,459 233 c459 332,382 438,254 438 c225 438,179 419,160 406 c159 406,158 405,157 405 c155 405,154 409,154 416 l154 475")
B_IN = "M252 36 c200 36,154 55,154 96 l154 329 c154 368,185 389,222 389 c313 389,373 317,373 212 c373 121,328 36,252 36"
D_OUT = ("M349 -6 l358 -4 c383 2,436 17,480 20 c484 20,486 25,486 35 c486 42,485 46,483 47 l474 48 c452 50,430 52,426 65 c422 84,420 109,420 141 l420 475")
D_BACK = ("l343 441 c343 429,341 423,336 423 c315 434,290 440,261 440 c146 440,38 325,38 196 c38 87,122 -4,233 -4 c266 -4,302 6,339 27"
          " c342 28,343 27,343 23 l343 11 c343 0,345 -6,349 -6")
D_IN = "M271 45 c179 45,124 128,124 225 c124 317,171 398,248 398 c315 398,343 368,343 340 l343 102 c343 67,316 45,271 45"
G_IN = "M275 45 c191 45,124 107,124 226 c124 313,169 398,248 398 c308 398,343 373,343 337 l343 105 c343 61,306 45,275 45"


def flip(path):
    """the same open path from its end to its start, as 'l ... c ...' beginning with a line to its end"""
    pts, segs = None, []
    for k, body in re.findall(r"([Mlc])([^Mlc]*)", path):
        v = [float(x) for x in re.findall(r"-?[\d.]+", body)]
        a = list(zip(v[::2], v[1::2]))
        if pts is not None:
            segs.append((k, a, pts))
        pts = a[-1]
    s = f"l{pts[0]} {pts[1]} "
    for k, a, start in reversed(segs):
        s += k + ",".join(f"{x} {y}" for x, y in a[-2::-1] + [start]) + " "
    return s


def turn(m, name, t):
    """True if the outer contour of that letter runs clockwise"""
    return sc.area(max(sc.contours(m.segs(name, t)), key=lambda c: abs(sc.area(c)))) < 0


def reverse_in_place(m, name):
    """turn a letter's outlines round, changing nothing else about it; it looks the same"""
    lines = sc.spline([clockwise(c, sc.area(c) > 0) for c in sc.contours(m.g[name]["own"])])
    b = m.block[name]
    i = b.index("SplineSet" + m.nl, b.index("Fore")) + len("SplineSet" + m.nl)
    m.read(b[:i] + m.nl.join(lines) + m.nl + b[b.index("EndSplineSet", i):])


def build(m):
    """{codepoint: (width, refs, contours)}"""
    n = m.by
    for c, like in (("ʃ", "t"), ("ʒ", "d"), ("ɜ", "ə")):         # joined below to letters that run the other way
        if turn(m, n[ord(c)], ID + (0, 0)) != turn(m, n[ord(like)], ID + (0, 0)):
            reverse_in_place(m, n[ord(c)])
    g = {}
    ref = lambda c, x=0, y=0, t=ID: (n.get(ord(c)) or f"uni{ord(c):04X}", (*t, x, y))        # noqa: E731

    def add(c, width, refs=(), cs=()):
        refs, cs = list(refs), list(cs)
        if refs and cs:                       # run the same way round as the letter referred to, or the overlap turns white
            way = turn(m, *refs[0])
            cs = [clockwise(x, way) for x in cs]
        g[c] = (width, refs, cs)

    # retroflex
    add("ʈ", 314, cs=[P("M157 374 l290 374 c297 387,300 400,300 412 c300 418,297 421,292 421 l236 421 l157 422 l157 521 c157 524,147 526,127 526"
                        " c127 521,111 491,81 455 c58 428,37 411,18 402 c17 401,17 399,17 395 c17 381,19 374,22 374 l80 374 " + flip("M157 100 " + tail(80)))])
    # s and z run into their tails in one outline
    add("ʂ", 359, cs=[P("M175 -11 c258 -11,329 48,329 127 c329 153,313 182,287 202 c250 230,184 263,143 295 c126 308,123 323,123 343 c123 382,147 402,195 402"
                        " c235 402,270 361,277 324 c278 319,283 317,292 317 c301 317,305 319,305 322 c304 359,300 393,293 424 c284 425,269 428,247 432"
                        " c224 435,206 437,191 437 c114 437,46 387,46 315 c46 274,72 238,124 208 c163 183,179 184,221 151 c240 135,248 116,248 93"
                        " c248 49,218 25,175 25 c126 25,77 72,69 112 c68 116,63 118,53 118 c50 118,46 116,41 112 c41 10,46 -60,70 -118 c92 -170,134 -214,165 -231"
                        " c168 -228,171 -223,173 -217 c174 -214,174 -211,173 -209 l165 -203 c154 -195,138 -176,124 -142 c110 -106,101 -52,99 2 c122 -7,146 -11,175 -11")])
    add("ʐ", 482, cs=[P("M49 0 l334 0 c335 -48,346 -86,364 -120 c390 -170,432 -214,463 -231 c466 -228,469 -223,471 -217 c472 -214,472 -211,471 -209 l463 -203"
                        " c452 -195,436 -176,421 -142 c402 -98,394 -44,394 4 c394 48,402 84,407 119 c402 127,393 131,378 131 c374 131,371 127,370 120 c355 69,334 40,278 40"
                        " l147 40 c139 40,135 42,135 47 c135 50,137 54,142 61 l396 402 c396 415,395 423,393 426 c349 421,308 418,271 418 l149 418 c125 418,93 420,54 424"
                        " c53 408,50 385,45 357 c40 328,38 312,38 309 c38 307,42 306,49 306 c63 306,71 308,73 312 c77 325,82 385,138 385 l287 384 l30 27 c29 26,29 25,29 23 c29 16,36 8,49 0")])
    # hooked tops
    add("ɓ", 497, cs=[P(B_BOWL + flip("M77 135 " + hook(77)) + " c77 58,65 14,65 6 c65 1,81 -4,86 -4 c90 -4,112 7,124 7 c137 7,187 -6,233 -6"), hole(B_IN)])
    add("ɗ", 560, cs=[P(D_OUT + flip("M343 441 " + hook(343)) + D_BACK), hole(D_IN)])
    add("ɦ", 523, cs=[P(H_STEM + " l358 116 c358 89,356 65,351 46 c348 37,310 26,294 26 c291 26,290 22,290 14 c290 5,291 0,294 -3 l399 2 l506 -3"
                        " c509 4,507 26,503 26 c490 26,446 37,443 46 c438 67,435 96,435 134 l435 242 " + H_ARCH + flip("M88 115 " + hook(88)) + H_FOOT)])
    add("ɧ", 505, cs=[P(H_STEM + " l358 46 c358 -39,341 -108,320 -142 c299 -176,277 -195,261 -203 l249 -209 c248 -210,248 -213,250 -216 c253 -223,257 -228,262 -231"
                        " c305 -215,363 -172,396 -120 c422 -79,435 -17,435 68 l435 242 " + H_ARCH + flip("M88 115 " + hook(88)) + H_FOOT)])
    # the bowl of ɠ and the top of ʛ run on into the hook
    add("ɠ", 570, cs=[P("M343 -7 c343 -104,307 -188,235 -189 c178 -190,159 -130,123 -130 c93 -130,78 -150,78 -190 c78 -210,131 -227,196 -227 c317 -227,420 -110,420 30"
                        " l420 325 c420 422,449 506,505 506 c545 506,560 443,589 443 c613 443,625 464,625 506 c611 532,579 545,533 545 c446 545,378 502,344 418"
                        " c318 434,292 440,265 440 c143 440,38 320,38 203 c38 95,124 -4,240 -4 c264 -4,296 6,336 26 c341 29,343 23,343 16".replace("545 c446", "545 c452")),
                      hole(G_IN)])
    add("ʛ", 585, cs=[P("M266 -5 c310 -5,331 -2,366 2 c381 4,409 11,429 18 c433 19,451 26,454 27 c467 32,473 36,473 39 c473 40,471 45,467 53 c462 61,460 69,460 77 l459 95"
                        " c458 106,458 116,458 126 c458 145,458 157,459 161 c459 164,461 167,464 169 c473 174,501 183,508 183 c510 183,511 188,511 198 c511 203,510 208,509 212"
                        " c468 209,440 208,426 208 c411 208,378 209,326 212 c324 209,323 204,323 196 c323 187,324 183,326 183 c338 183,376 176,379 169 c383 154,385 135,385 114"
                        " l385 110 l386 57 c386 52,384 49,381 47 c363 38,333 33,291 33 c188 33,113 132,113 231 c113 336,183 424,278 424 c363 424,411 394,423 334"
                        " c425 332,429 331,434 331 c447 331,453 334,453 341 l453 400 c453 478,470 540,505 540 c535 540,540 494,562 494 c581 494,591 511,591 543"
                        " c579 566,555 578,520 578 c456 578,412 522,398 440 c352 453,304 461,272 461 c136 461,28 353,28 222 c28 98,134 -5,266 -5")])
    add("ʄ", 300, [ref("ʃ")], [box(28, 4, 272, 50)])
    add("ⱱ", 545, cs=[P("M239 -6 c243 -14,265 -9,274 12 l424 344 c437 374,452 389,474 389 c492 389,498 376,513 376 c530 376,540 388,540 406 c540 427,518 438,488 438"
                        " c438 438,406 420,386 372 l272 109 l153 376 c152 378,150 382,150 383 c150 394,169 399,202 399 c206 399,209 423,206 428 c173 426,139 423,106 423"
                        " c71 423,37 426,2 428 c-1 425,-2 420,-2 412 c-2 403,-1 399,2 399 c35 399,57 395,64 382 c84 343,136 234,165 166 c203 76,228 19,239 -6")])
    # turned, crossed, lengthened
    add("ɟ", 301, [ref("f", 301, 425, (-1, 0, 0, -1))])
    add("ʋ", 439, [ref("υ")])
    add("ɾ", 395, cs=[P("M44 -3 l149 2 l256 -3 c259 4,257 26,253 26 c241 26,200 37,197 46 c192 67,189 96,189 135 l189 235 c189 325,215 392,268 392 c310 392,322 340,350 340"
                        " c374 340,386 359,386 399 c371 425,341 438,300 438 c205 438,111 330,111 205 l111 135 c111 99,108 69,102 46 c99 37,60 26,44 26 c41 26,40 21,40 12 c40 5,41 0,44 -3")])
    add("ɺ", 355, cs=[P("M198 549 l198 145 c198 102,162 55,121 55 c104 55,90 61,80 72 c70 83,59 89,47 89 c26 89,9 69,9 22 c22 3,48 -7,87 -7 c128 -7,175 31,199 67"
                        " l193 17 c192 12,193 -5,198 -4 l215 1 c225 4,270 12,341 23 c345 24,347 32,347 48 c347 52,309 47,289 71 c280 81,275 99,275 125 " + rise(198))])
    w = P("M701 314 c701 341,703 361,708 380 c711 389,753 398,769 398 c772 398,773 402,773 410 c773 419,772 424,769 427 l660 422 l553 427 c550 420,552 398,556 398"
          " c569 398,613 389,616 380 c621 359,624 334,624 295 l624 119 c624 91,573 53,533 53 c469 53,437 106,437 212 l437 314 c437 341,439 361,444 380"
          " c447 389,489 398,505 398 c508 398,509 402,509 410 c509 419,508 424,505 427 l396 422 l289 427 c286 420,288 398,292 398 c305 398,349 389,352 380"
          " c357 359,360 337,360 304 l360 191 c360 160,361 136,365 110 c365 91,323 53,274 53 c207 53,173 104,173 207 l173 320 c173 343,175 361,180 380"
          " c183 389,225 398,241 398 c244 398,245 402,245 410 c245 419,244 424,241 427 l132 422 l25 427 c22 420,24 398,28 398 c41 398,85 389,88 380"
          " c93 359,96 334,96 295 l96 184 c96 56,138 -8,222 -8 c275 -8,327 16,377 63 c390 26,427 -8,480 -8 c528 -8,587 27,618 59 c619 60,620 61,621 61"
          " c622 61,624 60,624 57 l624 -161 c624 -198,620 -227,613 -248 c614 -255,621 -264,626 -264 l628 -264 l633 -261 c650 -251,699 -233,767 -226"
          " c771 -226,773 -221,773 -210 c773 -203,771 -199,767 -199 l758 -199 c727 -199,710 -194,707 -183 c703 -163,701 -142,701 -119")
    add("ɰ", 800, cs=[w])
    add("ɫ", 251, [ref("l"), ref("\u0334", 126 - 161, 345 - 211)])
    add("ɬ", 290, [ref("l", 20)], [stroke([(280, 372), ((262, 318), (222, 292), (150, 292)), ((70, 292), (18, 312), (18, 352)),
                                           ((18, 386), (52, 396), (84, 378)), ((112, 362), (134, 330), (146, 290))], [24, 40, 42, 36, 30])])
    add("ɮ", 520, [ref("l"), ref("ʒ", 106)])
    add("ʡ", 405, [ref("ʔ")], [box(36, 126, 264, 172)])
    add("ʢ", 405, [ref("ʕ")], [box(138, 126, 366, 172)])
    # vowels
    om, _ = scaled(m, "Omega", 430 / 674, 9)
    om = sc.move(om, lambda x, y: (x, 430 - y))
    x0 = min(x for c in om for _, a in c for x, _ in a)
    add("ʊ", round(max(x for c in om for _, a in c for x, _ in a) - x0 + 44), cs=[clockwise(c) for c in shift(om, 22 - x0)])
    add("ɤ", 454, cs=[stroke([(22, 388), ((52, 432), (104, 440), (138, 366)), ((172, 292), (208, 214), (252, 128)), ((284, 64), (270, 8), (227, 8)),
                              ((184, 8), (170, 64), (202, 128)), ((246, 214), (282, 292), (316, 366)), ((350, 440), (402, 432), (432, 388))], [22, 66, 74, 40, 46, 40, 20])])
    add("ɞ", 356, cs=[P("M172 -6 c260 -6,322 38,322 106 c322 144,298 180,252 213 c292 233,312 260,312 293 c312 380,248 438,180 438 c92 438,28 340,28 215 c28 90,86 -6,172 -6"),
                      hole("M180 392 c226 392,256 344,256 288 c256 254,228 237,202 236 c182 235,166 230,166 215 c166 201,182 196,202 194 c246 188,266 152,266 114"
                           " c266 70,228 42,188 42 c128 42,104 130,104 215 c104 304,132 392,180 392")])
    way = turn(m, n[ord("ə")], ID + (0, 0))
    add("˞", 200, cs=[clockwise(c, way) for c in shift([stroke([(0, 236), ((14, 196), (62, 186), (88, 232)), ((106, 264), (118, 292), (152, 296))], [30, 44, 24])], 18)])
    add("ɚ", 530, [ref("ə")], [stroke([(348, 218), ((392, 212), (424, 224), (442, 256)), ((456, 282), (472, 298), (504, 300))], [30, 42, 24])])
    add("ɝ", 470, [ref("ɜ")], [stroke([(228, 214), ((300, 200), (350, 214), (374, 250)), ((392, 278), (410, 298), (444, 300))], [36, 42, 24])])
    # curls
    # c loses its lower end and runs on into the curl
    cc = P("M228 -7 c272 -7,314 16,346 40 l320 74 c302 64,280 58,254 58 c170 58,96 142,96 239 c96 362,158 399,212 399 c242 399,266 384,286 353 c306 326,312 318,336 318"
           " c360 318,372 340,372 385 c344 419,294 436,220 436 c96 436,26 332,26 209 c26 89,100 -7,228 -7")
    add("ɕ", 440, cs=[cc, stroke([(319, 47.5), ((368, 83), (412, 118), (388, 146)), ((354, 182), (300, 122), (278, 46)), ((264, 0), (248, -60), (210, -94))], [42, 38, 34, 24])])
    zz = P("M49 0 l380 0 l380 40 l147 40 c139 40,135 42,135 47 c135 50,137 54,142 61 l396 402 c396 415,395 423,393 426 c349 421,308 418,271 418 l149 418 c125 418,93 420,54 424"
           " c53 408,50 385,45 357 c40 328,38 312,38 309 c38 307,42 306,49 306 c63 306,71 308,73 312 c77 325,82 385,138 385 l287 384 l30 27 c29 26,29 25,29 23 c29 16,36 8,49 0")
    add("ʑ", 480, cs=[clockwise(c, turn(m, n[ord("d")], ID + (0, 0))) for c in (zz, stroke([(372, 20), ((436, 20), (470, 112), (418, 132)), ((372, 148), (346, 88), (334, 24)), ((326, -20), (308, -68), (270, -100))], [40, 38, 36, 24]))])
    j = P("M188 -20 l188 341 c188 358,190 383,193 407 c194 412,193 428,188 428 l185 428 l173 424 c163 421,116 412,45 401 c41 400,39 395,39 379 c39 376,77 383,97 359"
          " c106 349,111 331,111 305 l111 -20")
    add("ʝ", 290, [(next(r for r, _ in m.refs("j") if r != n[0x237]), next(tuple(t) for r, t in m.refs("j") if r != n[0x237]))] if m.g["j"]["refs"] else [],
        [j, stroke([(149.5, -10), ((149.5, -120), (128, -236), (62, -236)), ((14, -236), (4, -172), (54, -156)), ((112, -140), (196, -132), (256, -70))], [77, 44, 38, 22])]
        + ([] if m.g["j"]["refs"] else [max(sc.contours(m.g["j"]["own"]), key=lambda c: c[0][1][-1][1])]))
    # two letters joined
    for c, a, b, x in (("ʦ", "t", "s", 244), ("ʣ", "d", "z", 362), ("ʧ", "t", "ʃ", 178), ("ʤ", "d", "ʒ", 362), ("ʨ", "t", "ɕ", 172), ("ʥ", "d", "ʑ", 362)):
        if b in g:                            # ɕ and ʑ: turn them to run the same way round as t and d
            w0, r0, c0 = g[b]
            way = turn(m, n[ord(a)], ID + (0, 0))
            if (sc.area(max(c0, key=lambda k: abs(sc.area(k)))) < 0) != way:
                g[b] = (w0, r0, [clockwise(k, sc.area(k) > 0) for k in c0])
        wb = g[b][0] if b in g else m.g[n[ord(b)]]["w"]
        add(c, x + wb, [ref(a), ref(b, x)])
    # clicks and signs
    add("ʘ", 727, [ref("O"), ref(".", 363 - 117, 328 - 43)])
    add("ǀ", 190, cs=[box(69, -210, 121, 700)])
    add("ǁ", 330, [ref("ǀ"), ref("ǀ", 140)])
    add("ǃ", 280, [ref("!")])
    add("ǂ", 330, [ref("ǀ", 70)], [box(40, 160, 290, 206), box(40, 284, 290, 330)])
    add("‖", 390, [ref("|"), ref("|", 126)])
    add("ˈ", 150, cs=[P("M48 698 l102 698 l88 478 l62 478")])
    add("ˌ", 150, cs=[P("M48 18 l102 18 l88 -202 l62 -202")])
    up, down = P("M58 430 l182 430 l120 302"), P("M58 0 l182 0 l120 128")
    add("ː", 240, cs=[up, down])
    add("ˑ", 240, cs=[up])
    for c, y in zip("˥˦˧˨˩", (654, 490, 327, 164, 0)):
        add(c, 330, cs=[P(f"M244 0 l244 {y} l40 {y} l40 {y + 46} l244 {y + 46} l244 700 l290 700 l290 0") if 0 < y < 654 else
                        P("M244 0 l244 654 l40 654 l40 700 l290 700 l290 0") if y else P("M40 0 l40 46 l244 46 l244 700 l290 700 l290 0")])
    aw = m.g[n[0x2191]]["w"]
    for c, a in (("ꜛ", "↑"), ("ꜜ", "↓")):
        b = m.box(n[ord(a)])
        add(c, round(aw * .62), [ref(a, 0, 720 - .62 * max(b[3], m.box(n[0x2191])[3]), (.62, 0, 0, .62))])
    add("ˤ", 247, [ref("ʕ", 0, 366, (.61, 0, 0, .61))])
    add("ʵ", 256, [ref("ɻ", 0, 366, (.61, 0, 0, .61))])
    new = {f"uni{ord(c):04X}": sc.area(max(cs, key=lambda k: abs(sc.area(k)))) < 0 for c, (_, _, cs) in g.items() if cs}
    for c, (_, refs, _) in g.items():
        ways = {new[x[0]] if x[0] in new else turn(m, *x) for x in refs}
        if len(ways) > 1 and c != "ʘ":
            sys.exit(f"{c}: the joined letters run opposite ways, so their overlap would turn white")
    g["‿"] = (560, [], [P("M22 -56 c120 -190,440 -190,538 -56 l516 -44 c420 -146,140 -146,44 -44")])
    return g


def scaled(m, name, k, dx):
    cs = sc.contours(sc.Master.segs(m, name, (k, 0, 0, k, 0, 0)))
    return sc.grow(cs, dx, dx * .5), 0


def marks(m):
    """{codepoint: (contours, refs, where)}; where is 'bottom', 'top' or '' (sits between two letters)"""
    t = 34
    ring = lambda s: [P(" ".join(["M0 -30 c42 -30,76 -64,76 -108 c76 -152,42 -186,0 -186 l0 -152 c24 -152,42 -134,42 -108 c42 -82,24 -64,0 -64"]))] if s else None        # noqa: E731
    right = ring(1)
    left = [clockwise(c) for c in sc.move(right, lambda x, y: (-x, y))]
    out = {
        0x339: (right, "bottom"), 0x31C: (left, "bottom"),
        0x31D: ([box(-t / 2, -170, t / 2, -40), box(-90, -204, 90, -170)], "bottom"),
        0x31E: ([box(-90, -74, 90, -40), box(-t / 2, -204, t / 2, -74)], "bottom"),
        0x318: ([box(-82, -139, 48, -105), box(48, -212, 82, -32)], "bottom"),
        0x319: ([box(-48, -139, 82, -105), box(-82, -212, -48, -32)], "bottom"),
        0x32A: ([P("M-104 -164 l-104 -44 l104 -44 l104 -164 l70 -164 l70 -78 l-70 -78 l-70 -164")], "bottom"),
        0x33A: ([P("M-104 -44 l-104 -164 l104 -164 l104 -44 l70 -44 l70 -130 l-70 -130 l-70 -44")], "bottom"),
        0x33B: ([P("M-84 -200 l-84 -32 l84 -32 l84 -200"), hole("M-50 -166 l-50 -66 l50 -66 l50 -166")], "bottom"),
        0x33C: ([P("M-120 -104 c-108 -56,-24 -44,0 -92 c24 -44,108 -56,120 -104 l92 -112 c76 -86,28 -86,0 -140 c-28 -86,-76 -86,-92 -112")], "bottom"),
        0x31A: ([P("M-30 700 l100 700 l100 540 l66 540 l66 666 l-30 666")], ""),
        0x361: ([P("M-216 716 c-150 836,150 836,216 716 l190 706 c120 790,-120 790,-190 706")], ""),
        0x35C: ([P("M-216 -70 c-150 -190,150 -190,216 -70 l190 -60 c120 -144,-120 -144,-190 -60")], ""),
        0x1DC4: ([P("M-150 510 l-150 556 l2 556 c50 580,110 640,128 654 c146 650,160 640,160 626 c140 590,70 530,22 510")], "top"),
        0x1DC5: ([P("M150 510 l150 556 l-2 556 c-50 580,-110 640,-128 654 c-146 650,-160 640,-160 626 c-140 590,-70 530,-22 510")], "top"),
        0x1DC8: ([P("M-196 616 c-160 578,-126 540,-96 506 c-86 502,-74 502,-66 508 l22 576 c52 552,92 528,132 506 c142 506,146 512,146 520 c120 560,76 610,46 640"
                    " c34 646,20 646,10 638 l-76 572 c-104 602,-132 632,-158 650 c-180 650,-196 636,-196 616")], "top"),
    }
    return out


def put_mark(m, u, cs, where):
    name = f"uni{u:04X}"
    ys = [y for c in cs for _, a in c for _, y in a]
    lines = ["GlyphClass: 4", "Flags: HW"]
    if where == "bottom":
        for k, kind in (("bottom", "basechar"), ("bottom_mk", "basemark")):
            lines += [f'AnchorPoint: "{k}" 0 0 mark 0', f'AnchorPoint: "{k}" 0 {round(min(ys))} {kind} 0']
    elif where == "top":
        for k, kind in (("top", "basechar"), ("top_mk", "basemark")):
            lines += [f'AnchorPoint: "{k}" 0 430 mark 0', f'AnchorPoint: "{k}" 0 {round(max(ys)) - 60} {kind} 0']
    m.put(name, 0, cs=cs, u=u)
    b = m.block[name]
    assert b.count("Flags: W") == 1
    m.block[name] = b.replace("Flags: W", m.nl.join(lines))


def foot(low):
    """where an accent below attaches: the baseline, or the end of a tail"""
    return round(low) if low < -60 else 0


def attach(m, k_slant=0):
    """give every letter without them the points accents attach to, and the accents that lacked it theirs"""
    done = []
    for u in [*range(0x41, 0x2B0), *range(0x370, 0x530), *range(0x1E00, 0x2000), 0x2C71]:
        c = m.by.get(u)
        if not c or unic(chr(u)) not in ("Ll", "Lu") and chr(u) not in "ʔʕʖʡʢ" or not m.segs(c):
            continue
        have = {a for a, _, _, kind in m.g[c]["anchors"] if kind == "basechar"}
        x0, y0, x1, y1 = m.box(cs=sc.move(sc.contours(m.segs(c)), lambda x, y: (x - k_slant * y, y)))
        for a, y in (("top", round(y1) if y1 > 500 else 430), ("bottom", foot(y0))):
            if a not in have:
                m.anchor(c, a, (x0 + x1) / 2 + k_slant * y, y)
                done.append(chr(u))
        if chr(u) in "pqJ" + "f" * bool(k_slant):               # an accent below goes under the tail, not through it
            tail = [(x, y) for a, x, y, kind in m.g[c]["anchors"] if a == "bottom" and kind == "basechar" and y > -60]
            if tail:
                x, y = tail[0]
                m.block[c] = re.sub(r'^AnchorPoint: "bottom" \S+ \S+ basechar 0', f'AnchorPoint: "bottom" {round(x + k_slant * (y0 - y))} {round(y0)} basechar 0', m.block[c], flags=re.M)
                m.read(m.block[c])
                done.append(chr(u))
    y1 = m.box(cs=sc.contours(m.segs("t")))[3]                    # t is taller than the x-height
    low = [(x, y) for a, x, y, kind in m.g["t"]["anchors"] if a == "top" and kind == "basechar" and y < y1 - 30]
    if low:
        x, y = low[0]
        m.read(re.sub(r'^AnchorPoint: "top" \S+ \S+ basechar 0', f'AnchorPoint: "top" {round(x + k_slant * (y1 - y))} {round(y1)} basechar 0', m.block["t"], flags=re.M))
        done.append("t")
    # accents that had no attachment point, or one that sets them on or far from the letter
    for u, side, white in [(u, "bottom", 65) for u in (0x325, 0x330, 0x324, 0x331, 0x32D, 0x32E, 0x332, 0x333, 0x347)] + [(0x305, "top", 80), (0x33F, "top", 80)]:
        c = m.by[u]
        x0, y0, x1, y1 = m.box(cs=sc.move(sc.contours(m.segs(c)), lambda x, y: (x - k_slant * y, y)))
        near, far = (y1, y0) if side == "bottom" else (y0, y1)
        sign = 1 if side == "bottom" else -1
        old = [y for a, _, y, k in m.g[c]["anchors"] if k == "mark" and a == side]
        if old and 40 < sign * (old[0] - near) < 150:
            continue
        x, at = (x0 + x1) / 2, near + sign * white
        points = [(side, at, "mark"), (side, far, "basechar")]
        if any(a == "bottom_mk" for a, *_ in m.g["dotbelowcomb"]["anchors"]):        # accents on accents
            points += [(side + "_mk", at, "mark"), (side + "_mk", far, "basemark")]
        b = re.sub(r'^AnchorPoint: .*\r?\n', "", m.block[c], flags=re.M)
        k = b.index("LayerCount:")
        m.read(b[:k] + "".join(f'AnchorPoint: "{a}" {round(x + k_slant * y)} {round(y)} {kind} 0{m.nl}' for a, y, kind in points) + b[k:])
        done.append(chr(u))
    return sorted(set(done))


TALL = "ʈɓɗɦɧʄɺɫɬɮʡʢʦʣʧʤʨʥ"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS, add_help=False)
    ap.add_argument("--write", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("-h", "--help", action="help", help=argparse.SUPPRESS)
    a = ap.parse_args()
    m = sc.Master(MASTER)
    g, mk = build(m), marks(m)
    for c, (w, refs, cs) in g.items():
        name = m.by.get(ord(c)) or f"uni{ord(c):04X}"
        at = []
        if c.isalpha() and unic(c) == "Ll":
            at = [("top", w / 2, 717 if c in TALL else 430), ("bottom", w / 2, foot(m.box(cs=cs)[1]) if cs else 0)]
        m.put(name, w, refs, cs, at, ord(c))
    for u, (cs, where) in mk.items():
        put_mark(m, u, cs, where)
    print("accents can now be set on: " + ("".join(attach(m)) or "(all could already)"))
    print(f"{len(g)} letters and signs: {''.join(g)}\n{len(mk)} accents: {' '.join(f'{u:04X}' for u in mk)}")
    if a.write:
        m.save()
        print(f"written to {MASTER.name}")


def unic(c):
    import unicodedata
    return unicodedata.category(c)


if __name__ == "__main__":
    main()
