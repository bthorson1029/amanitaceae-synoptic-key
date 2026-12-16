#!/usr/bin/env python3
"""Generate the illustrated choices -> data/illustrations.json.

Milestone 3, item 5: the first three characters to illustrate are volva form,
cap-margin striation and bulb form. Every drawing is generated here from simple
geometry rather than drawn by hand, so that all drawings of a character share
one view, one scale and one stroke weight, and a reviewer's correction is a
code change that rebuilds the whole set consistently.

Conventions (apply to every drawing):
  * 120 x 120 viewBox on a light card, so the drawings read the same on the
    app's dark theme and when printed. Corners are rounded by the app's CSS, so
    no drawing needs an id (several copies of one drawing share a page).
  * Scale bar top-left = 1 cm (20 units). Stems are drawn 8 mm wide.
  * Base drawings (volva, bulb): side view of the lower stem after the whole
    base has been dug out. The soil line is drawn as a dashed line with the
    soil shown translucent, so the part that was underground stays visible.
  * Striation drawings: the cap seen from directly above, margin at the top.

Each entry carries:
  term   the technical term (the plain-language label lives with the Simple
         question in build_sections.py, so there is one source for it)
  desc   an accessible description of what the drawing shows, for screen readers
  svg    the drawing itself (decorative to assistive tech: the button carries
         the label and the description)
  review "draft" until a reviewer signs off on drawing and caption

    python3 pipeline/build_illustrations.py [out_path]
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "illustrations.json")

INK = "#34322b"
CARD = "#f3efe4"
STEM = "#fbf8ef"
TISSUE = "#ffffff"
SHADE = "#ddd3bf"
WART = "#b4ab98"
SOIL = "#a98a63"
CAP = "#d8c299"
CAP_DARK = "#a88f62"
SW = 1.6          # stroke width used everywhere
SOIL_Y = 74       # soil line for base drawings
CX = 60           # stem axis
HW = 8            # stem half-width (8 mm stem at 20 units/cm)
L, R = CX - HW, CX + HW


def f(x):
    """Format a coordinate compactly and deterministically."""
    s = f"{x:.1f}"
    return s[:-2] if s.endswith(".0") else s


def frame(body, soil=True):
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" '
        'focusable="false" aria-hidden="true">',
        f'<rect width="120" height="120" fill="{CARD}"/>',
    ]
    parts.append(body)
    if soil:
        # translucent soil over the buried part, then the soil line
        parts.append(f'<rect y="{SOIL_Y}" width="120" height="{120 - SOIL_Y}" '
                     f'fill="{SOIL}" fill-opacity=".22"/>')
        parts.append(f'<path d="M4 {SOIL_Y}H116" stroke="{SOIL}" stroke-width="{SW}" '
                     'stroke-dasharray="5 3"/>')
    # scale bar: 1 cm = 20 units
    parts.append(f'<path d="M8 12H28M8 9V15M28 9V15" stroke="{INK}" stroke-width="1.2" fill="none"/>'
                 f'<text x="18" y="24" font-size="8" text-anchor="middle" fill="{INK}" '
                 'font-family="sans-serif">1 cm</text>')
    parts.append("</svg>")
    return "".join(parts)


def shape(d, fill=STEM, extra=""):
    return f'<path d="{d}" fill="{fill}" stroke="{INK}" stroke-width="{SW}" stroke-linejoin="round"{extra}/>'


def line(d, w=SW, color=INK, extra=""):
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linecap="round"{extra}/>'


# ---------------------------------------------------------------- stem bases
STRAIGHT = f"M{L} -2V88Q{L} 94 {CX} 94Q{R} 94 {R} 88V-2Z"
GLOBOSE = f"M{L} -2V60C38 62 38 96 {CX} 96C82 96 82 62 {R} 60V-2Z"
NAPIFORM = f"M{L} -2V60C34 63 34 84 55 96L{CX} 108L65 96C86 84 86 63 {R} 60V-2Z"
MARGINATE = (f"M{L} -2V64L37 66Q34 67 35 70C37 88 49 96 {CX} 96"
             f"C71 96 83 88 85 70Q86 67 83 66L{R} 64V-2Z")
ROOTING = f"M{L} -2V58C47 68 49 82 55 98L{CX} 116L65 98C71 82 73 68 {R} 58V-2Z"
ABRUPT = f"M{L} -2V62L36 68C37 80 50 92 {CX} 100C70 92 83 80 84 68L{R} 62V-2Z"
SLIGHT = f"M{L} -2V76C49 82 49 92 {CX} 94C71 92 71 82 {R} 76V-2Z"   # bare base, slight swelling


def warts_pyramidal():
    # small triangles standing out from the bulb outline and lower stem
    pts = [(44, 66, -1), (40, 74, -1), (40, 83, -1), (46, 91, -1),
           (76, 66, 1), (80, 74, 1), (80, 83, 1), (74, 91, 1),
           (51, 52, -1), (69, 52, 1), (51, 44, -1), (69, 44, 1)]
    out = []
    for x, y, side in pts:
        tip = x + side * 6
        out.append(shape(f"M{x} {y - 3}L{tip} {y}L{x} {y + 3}Z", WART))
    # a few on the face of the bulb
    for x, y in [(56, 74), (64, 80), (54, 86), (66, 70)]:
        out.append(shape(f"M{x - 3} {y + 2}L{x} {y - 4}L{x + 3} {y + 2}Z", WART))
    return "".join(out)


def patches_floccose():
    blobs = [
        "M44 70l5-3 4 2-1 5-6 1z", "M63 67l6-1 3 4-4 3-5-2z", "M48 82l5-1 3 3-3 4-5-2z",
        "M66 84l6 0 1 4-5 2-3-3z", "M57 90l4-1 2 3-4 2z", "M53 52l4 1 0 4-4 0z",
        "M64 46l3 1-1 4-3-1z", "M40 76l3-1 1 3-3 1z", "M76 74l4 0-1 4-3-1z",
    ]
    return "".join(shape(d, WART) for d in blobs)


def powdery():
    # deterministic low-discrepancy stipple (R2 sequence) over the lower stem
    # and the slightly swollen base, kept just inside the outline
    dots = []
    for i in range(1, 220):
        u = (i * 0.7548776662) % 1
        v = (i * 0.5698402910) % 1
        y = 34 + v * 60
        half = HW + (3 if y > 76 else 0) - (max(0, y - 86) * 0.9)
        x = CX + (u * 2 - 1) * (half - 1.2)
        if half < 2:
            continue
        dots.append(f'<circle cx="{f(x)}" cy="{f(y)}" r=".75" fill="{INK}" fill-opacity=".55"/>')
    return "".join(dots)


def ring_zones():
    out = []
    for y, hw in [(42, 10), (50, 11), (58, 13)]:
        out.append(shape(f"M{CX - hw} {y}Q{CX} {y + 5} {CX + hw} {y}V{y + 3}Q{CX} {y + 8} {CX - hw} {y + 3}Z",
                         TISSUE))
    return "".join(out)


def missing_base():
    # stem snapped above the soil; the base is still in the ground, unseen
    stem = shape(f"M{L} -2V66L55 63L58 68L61 62L64 67L{R} 64V-2Z")
    ghost = (f'<path d="M{L} 72V88Q{L} 96 {CX} 96Q{R} 96 {R} 88V72" fill="none" stroke="{INK}" '
             f'stroke-width="1.2" stroke-dasharray="3 3" stroke-opacity=".6"/>')
    q = (f'<text x="{CX}" y="91" font-size="16" font-weight="700" text-anchor="middle" '
         f'fill="{INK}" fill-opacity=".7" font-family="sans-serif">?</text>')
    return stem + ghost + q


def saccate():
    inner = f"M45 47C44 66 46 84 {CX} 90C74 84 76 66 75 47Z"
    wall = (f"M34 48L40 54L45 47C44 66 46 84 {CX} 90C74 84 76 66 75 47L80 54L86 48"
            f"C88 72 84 98 {CX} 100C36 98 32 72 34 48Z")
    stem = f"M{L} -2V84Q{L} 89 {CX} 89Q{R} 89 {R} 84V-2Z"
    return shape(inner, SHADE) + shape(stem) + shape(wall, TISSUE)


def limbate():
    collar_l = f"M42 68C37 62 36 55 37 49L41 53L44 48L47 53C47 58 49 61 {L} 63Z"
    collar_r = f"M78 68C83 62 84 55 83 49L79 53L76 48L73 53C73 58 71 61 {R} 63Z"
    return shape(GLOBOSE) + shape(collar_l, TISSUE) + shape(collar_r, TISSUE)


def marginate_rim():
    rim = f"M35 70Q34 62 38 60L41 66M85 70Q86 62 82 60L79 66"
    gutter = f"M41 66Q{CX} 72 79 66"
    return shape(MARGINATE) + line(rim) + line(gutter, 1.2)


VOLVA = {
    "saccate membranous": dict(
        svg=saccate(),
        term="Saccate volva (membranous sac)",
        desc="The stem base sits inside a loose, thin-walled white sac with a lobed upper rim. "
             "There is a gap between the sac wall and the stem."),
    "limbate collar": dict(
        svg=limbate(),
        term="Limbate volva (collar on the bulb)",
        desc="A round bulb with a short membranous collar rising from its top edge. "
             "The collar's upper rim stands free of the stem."),
    "friable-floccose patches/warts": dict(
        svg=shape(GLOBOSE) + patches_floccose(),
        term="Friable, floccose volval patches",
        desc="A round bulb scattered with soft, irregular grey patches and crumbs of tissue. "
             "There is no sac and no free rim."),
    "conical/pyramidal warts": dict(
        svg=shape(GLOBOSE) + warts_pyramidal(),
        term="Conical or pyramidal volval warts",
        desc="A round bulb and lower stem studded with small, hard, pointed warts standing out "
             "from the surface."),
    "powdery-mealy": dict(
        svg=shape(SLIGHT) + powdery(),
        term="Pulverulent (powdery-mealy) volva",
        desc="A slightly swollen stem base dusted with fine powder or meal. "
             "There is no sac, collar or wart."),
    "circumscissile ring-zones": dict(
        svg=shape(GLOBOSE) + ring_zones(),
        term="Circumscissile volva (concentric ring-zones)",
        desc="A round bulb with two or three rolled bands of tissue circling the stem just above it, "
             "like stacked rings."),
    "marginate-bulb rim": dict(
        svg=marginate_rim(),
        term="Marginate bulb with a volval rim (gutter)",
        desc="A broad bulb with a flat top whose outer edge rises into a thin, sharp rim, "
             "leaving a gutter between the rim and the stem."),
    "absent": dict(
        svg=shape(SLIGHT),
        term="Volva absent (base observed bare)",
        desc="The whole base has been dug out. It is intact, slightly swollen and bare, "
             "with no sac, collar, warts or powder."),
}
VOLVA_UNKNOWN = dict(
    svg=missing_base(),
    plain="Base missing, broken or left in the ground",
    term="Base not observed",
    desc="The stem is snapped off above the soil line. A dashed outline and a question mark "
         "show that the base was not seen. This is different from a bare base: choose "
         "Can't tell, not Nothing.")

BULB = {
    "none": dict(svg=shape(STRAIGHT), term="No basal bulb (equal stem)",
                 desc="The stem stays the same width right to its rounded end."),
    "globose/subglobose": dict(svg=shape(GLOBOSE), term="Globose to subglobose bulb",
                               desc="The stem ends in a round ball about twice the stem's width."),
    "napiform": dict(svg=shape(NAPIFORM), term="Napiform (turnip-shaped) bulb",
                     desc="A broad bulb, widest near its top, narrowing to a short pointed root "
                          "like a turnip."),
    "marginate": dict(svg=shape(MARGINATE) + line(f"M37 66H83", 1.2),
                      term="Marginate bulb",
                      desc="A broad bulb with a flat top and a distinct shoulder or rim where it "
                           "meets the stem."),
    "fusiform-rooting": dict(svg=shape(ROOTING), term="Fusiform, rooting base",
                             desc="The base swells only slightly, then tapers into a long root "
                                  "reaching well below the soil line."),
    "abrupt": dict(svg=shape(ABRUPT), term="Abruptly bulbous base",
                   desc="The stem widens suddenly into a bulb with a flat top and a pointed "
                        "bottom, like a spinning top."),
}

# ---------------------------------------------------------------- cap margin
CAP_C = (60, 118)
CAP_R = 92


def cap(kind):
    cx, cy = CAP_C
    a0, a1 = -44, 44

    def pt(a, r):
        t = math.radians(a)
        return cx + r * math.sin(t), cy - r * math.cos(t)

    out = []
    # margin outline: the cap is a disc centred below the frame and clipped by
    # the viewBox, so only the margin shows; scalloped where grooves are deep
    pts = []
    for i in range(0, 281):
        a = -70 + 140 * i / 280
        r = CAP_R
        if kind == "long":
            r -= 1.6 * (1 - math.cos(math.radians(a * 24)))
        pts.append(pt(a, r))
    d = "M" + "L".join(f"{f(x)} {f(y)}" for x, y in pts) + "L140 140L-20 140Z"
    out.append(f'<path d="{d}" fill="{CAP}" stroke="{INK}" stroke-width="{SW}" '
               'stroke-linejoin="round"/>')
    # darker disc toward the centre, as on most caps
    out.append(f'<circle cx="{cx}" cy="{cy}" r="34" fill="{CAP_DARK}" fill-opacity=".45"/>')
    if kind in ("short", "long"):
        length = 9 if kind == "short" else 34
        w = 1.1 if kind == "short" else 1.6
        step = 4 if kind == "short" else 7.5
        a = a0 + step / 2
        while a < a1:
            xa, ya = pt(a, CAP_R - (0.6 if kind == "short" else 3))
            xb, yb = pt(a, CAP_R - length)
            out.append(line(f"M{f(xa)} {f(ya)}L{f(xb)} {f(yb)}", w))
            a += step
    return "".join(out)


STRIATION = {
    "nonstriate": dict(svg=cap("none"), term="Non-striate margin",
                       desc="Cap seen from above. The edge is a smooth, unbroken curve with no "
                            "radial lines."),
    "short-striate": dict(svg=cap("short"), term="Short-striate margin",
                          desc="Cap seen from above. Fine, short radial lines run in from the edge "
                               "for about a tenth of the way to the centre."),
    "long-striate/sulcate": dict(svg=cap("long"), term="Long-striate to sulcate margin",
                                 desc="Cap seen from above. Deep radial grooves run a third or more of "
                                      "the way to the centre, and the edge is scalloped between them."),
}


def build(out_path=None):
    def pack(states):
        return {k: dict(term=v["term"], desc=v["desc"], svg=frame(v["svg"], soil=v.get("soil", True)),
                        review="draft") for k, v in states.items()}

    striation = {k: dict(term=v["term"], desc=v["desc"], svg=frame(v["svg"], soil=False),
                         review="draft") for k, v in STRIATION.items()}
    data = {
        "version": 1,
        "status": "draft: drawings and captions await review before the set is expanded",
        "conventions": "Same view, scale and stroke weight within each character. "
                       "Scale bar = 1 cm. Base drawings are side views after digging the whole "
                       "base out, with the soil line dashed.",
        "characters": {
            "volva_form": {
                "view": "Side view of the lower stem, dug out, soil line dashed",
                "states": pack(VOLVA),
                "unknown": dict(plain=VOLVA_UNKNOWN["plain"], term=VOLVA_UNKNOWN["term"],
                                desc=VOLVA_UNKNOWN["desc"], svg=frame(VOLVA_UNKNOWN["svg"]),
                                review="draft"),
            },
            "pileus_striation": {
                "view": "Cap seen from directly above, margin at the top",
                "states": striation,
            },
            "bulb_form": {
                "view": "Side view of the lower stem, dug out, soil line dashed",
                "states": pack(BULB),
            },
        },
    }
    # every illustrated state must exist in the locked vocabulary
    chars = {c["id"]: c for c in json.load(open(os.path.join(ROOT, "data", "characters.json"),
                                               encoding="utf-8"))["characters"]}
    for cid, spec in data["characters"].items():
        vocab = set(chars[cid]["states"])
        drawn = set(spec["states"])
        if drawn != vocab:
            raise SystemExit(f"{cid}: drawings {sorted(drawn ^ vocab)} do not match the vocabulary")
    out_path = out_path or OUT
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    n = sum(len(s["states"]) + ("unknown" in s) for s in data["characters"].values())
    print(f"Wrote {out_path}  ({n} drawings across {len(data['characters'])} characters)")
    return out_path


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else None)
