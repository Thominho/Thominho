#!/usr/bin/env python3
"""Generates every SVG in ../assets. No dependencies: python3 tools/build.py

The name in the header is pre-rendered to outlines in title.json (Archivo,
weight 800), because GitHub serves README images with a CSP that blocks
embedded fonts. Everything else uses the viewer's monospace font, laid out
on a fixed character grid so the typing animation lines up in any font.
"""
import html
import json
import pathlib
import random
import textwrap

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

RED = "#e8232a"
CYAN = "#19e6ff"
WHITE = "#f1f1f1"
GREY = "#8a8f98"
DIM = "#4c5058"
BG = "#0a0a0b"
BAR = "#141416"
EDGE = "#26262b"
MONO = ('ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,'
        '"Liberation Mono","DejaVu Sans Mono",monospace')
CW = 0.6  # monospace advance, in em

PROMPT = [("thominho", RED), ("@", GREY), ("fsociety", RED), (":", GREY),
          ("~", WHITE), ("$ ", GREY)]

_uid = 0


def uid(prefix):
    global _uid
    _uid += 1
    return f"{prefix}{_uid}"


def esc(s):
    return html.escape(s, quote=False)


def seglen(segs):
    return sum(len(t) for t, _ in segs)


def mono(x, y, size, segs, weight=None, extra=""):
    """Text on a fixed grid: every glyph gets its own x, spaces are skipped."""
    cw = size * CW
    out, i = [], 0
    for text, color in segs:
        xs, chars = [], []
        for ch in text:
            if ch != " ":
                xs.append(f"{x + i * cw:.1f}")
                chars.append(ch)
            i += 1
        if chars:
            out.append(f'<tspan x="{" ".join(xs)}" fill="{color}">'
                       f'{esc("".join(chars))}</tspan>')
    w = f' font-weight="{weight}"' if weight else ""
    return (f'<text class="m" y="{y}" font-size="{size}"{w}{extra}>'
            f'{"".join(out)}</text>')


def shown(inner, show, hide=None):
    """Hidden until `show` seconds, hidden again at `hide`."""
    s = f'<set attributeName="visibility" to="visible" begin="{show}s" fill="freeze"/>'
    if hide is not None:
        s += f'<set attributeName="visibility" to="hidden" begin="{hide}s" fill="freeze"/>'
    return f'<g visibility="hidden">{s}{inner}</g>'


def blink(begin, end=None):
    e = f' end="{end}s"' if end is not None else ""
    return (f'<animate attributeName="opacity" values="1;0" calcMode="discrete" '
            f'dur="1.1s" begin="{begin}s"{e} repeatCount="indefinite"/>')


def typed(defs, x, y, size, segs, begin, per, seed, weight=None,
          cursor=None, cursor_color=WHITE):
    """A line that types itself out. Returns (svg, end_time).

    cursor = (show, hide): the block cursor appears at `show`, blinks until
    typing starts, follows the text, and disappears at `hide` (None = stays
    and blinks forever).
    """
    rnd = random.Random(seed)
    n = seglen(segs)
    cw = size * CW
    times = [0.0]
    for _ in range(n):
        times.append(times[-1] + per * (0.55 + rnd.random() * 0.9))
    dur = times[-1]
    kt = ";".join(f"{t / dur:.4f}" for t in times)
    widths = ";".join(f"{i * cw:.1f}" for i in range(n + 1))
    xs = ";".join(f"{x + i * cw:.1f}" for i in range(n + 1))
    anim = f'calcMode="discrete" keyTimes="{kt}" dur="{dur:.3f}s" begin="{begin}s" fill="freeze"'

    cid = uid("c")
    defs.append(f'<clipPath id="{cid}"><rect x="{x - 1}" y="{y - size * 1.1:.1f}" '
                f'height="{size * 1.6:.1f}" width="0">'
                f'<animate attributeName="width" values="{widths}" {anim}/></rect></clipPath>')
    svg = f'<g clip-path="url(#{cid})">{mono(x, y, size, segs, weight)}</g>'

    end = begin + dur
    if cursor:
        show, hide = cursor
        rect = (f'<rect x="{x}" y="{y - size * 0.86:.1f}" width="{cw * 0.92:.1f}" '
                f'height="{size * 1.1:.1f}" fill="{cursor_color}">'
                f'<animate attributeName="x" values="{xs}" {anim}/>')
        if show < begin:
            rect += blink(show, begin)
        if hide is None:
            rect += blink(end + 0.15)
        rect += "</rect>"
        svg += shown(rect, show, hide)
    return svg, end


def cursor_at(x, y, size, show, color=WHITE):
    cw = size * CW
    rect = (f'<rect x="{x:.1f}" y="{y - size * 0.86:.1f}" width="{cw * 0.92:.1f}" '
            f'height="{size * 1.1:.1f}" fill="{color}">{blink(show)}</rect>')
    return shown(rect, show)


def crt_defs(w, h):
    """Scanlines, grain, vignette and a slow scan band, shared by the terminals."""
    return f'''
<pattern id="scan" width="4" height="3" patternUnits="userSpaceOnUse">
  <rect width="4" height="1" fill="#000" fill-opacity=".38"/></pattern>
<filter id="grain" x="0" y="0" width="100%" height="100%">
  <feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" stitchTiles="stitch"/>
  <feColorMatrix type="saturate" values="0"/></filter>
<radialGradient id="vig" cx=".5" cy=".45" r=".75">
  <stop offset=".55" stop-color="#000" stop-opacity="0"/>
  <stop offset="1" stop-color="#000" stop-opacity=".6"/></radialGradient>
<linearGradient id="band" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#fff" stop-opacity="0"/>
  <stop offset=".5" stop-color="#fff" stop-opacity=".035"/>
  <stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<clipPath id="win"><rect width="{w}" height="{h}" rx="12"/></clipPath>'''


def crt_overlay(w, h):
    return f'''
<rect width="{w}" height="{h}" fill="url(#scan)"/>
<rect width="{w}" height="{h}" filter="url(#grain)" opacity=".06"/>
<rect width="{w}" height="140" y="-140" fill="url(#band)">
  <animateTransform attributeName="transform" type="translate" from="0 0" to="0 {h + 140}"
    dur="7s" repeatCount="indefinite"/></rect>
<rect width="{w}" height="{h}" fill="url(#vig)"/>'''


def doc(w, h, defs, body, label):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">\n'
            f'<title>{esc(label)}</title>\n'
            f'<style>.m{{font-family:{MONO}}}</style>\n'
            f'<defs>{"".join(defs)}</defs>\n{body}\n</svg>\n')


# ---------------------------------------------------------------- header

def glitch_layers(title_d, x, y, begin, cycle):
    """The name in red with a glow, glitching (RGB split + slices) every cycle."""
    rnd = random.Random(7)
    frames = 8
    step = 0.055
    burst_end = frames * step
    kt = [i * step / cycle for i in range(frames)] + [burst_end / cycle]
    kts = ";".join(f"{k:.4f}" for k in kt)
    anim = f'calcMode="discrete" keyTimes="{kts}" dur="{cycle}s" begin="{begin}s" repeatCount="indefinite"'

    defs = [f'<path id="ttl" d="{title_d}"/>',
            '<filter id="glow" x="-10%" y="-30%" width="120%" height="160%">'
            '<feGaussianBlur in="SourceGraphic" stdDeviation="9" result="b"/>'
            '<feComponentTransfer in="b" result="bb"><feFuncA type="linear" slope=".75"/></feComponentTransfer>'
            '<feMerge><feMergeNode in="bb"/><feMergeNode in="SourceGraphic"/></feMerge></filter>']

    def slice_clip(name):
        ys, hs = [], []
        for _ in range(frames):
            top = rnd.uniform(-110, -10)
            ys.append(f"{top:.0f}")
            hs.append(f"{rnd.uniform(8, 34):.0f}")
        ys.append("0")
        hs.append("0")
        defs.append(f'<clipPath id="{name}"><rect x="-40" width="800" y="0" height="0">'
                    f'<animate attributeName="y" values="{";".join(ys)}" {anim}/>'
                    f'<animate attributeName="height" values="{";".join(hs)}" {anim}/>'
                    f'</rect></clipPath>')

    def shake(amp):
        v = [f"{rnd.uniform(-amp, amp):.1f} 0" for _ in range(frames)] + ["0 0"]
        return (f'<animateTransform attributeName="transform" type="translate" '
                f'values="{";".join(v)}" {anim}/>')

    slice_clip("s1")
    slice_clip("s2")
    slice_clip("s3")
    body = f'''
<g transform="translate({x} {y})" opacity="0">
  <animate attributeName="opacity" values="0;1;0;1;.35;1" keyTimes="0;.18;.3;.5;.7;1"
    calcMode="discrete" dur=".5s" begin="{begin}s" fill="freeze"/>
  <g>{shake(3)}<use href="#ttl" fill="{RED}" filter="url(#glow)"/></g>
  <g clip-path="url(#s1)">{shake(14)}<use href="#ttl" fill="{CYAN}" opacity=".85"/></g>
  <g clip-path="url(#s2)">{shake(18)}<use href="#ttl" fill="{WHITE}"/></g>
  <g clip-path="url(#s3)">{shake(10)}<use href="#ttl" fill="{RED}"/></g>
</g>'''
    return defs, body


def header():
    W, H = 1000, 452
    title = json.loads((ROOT / "tools" / "title.json").read_text())
    defs = [crt_defs(W, H)]
    p = []

    # window + title bar
    p.append(f'<rect width="{W}" height="{H}" fill="{BG}"/>')
    p.append(f'<rect width="{W}" height="40" fill="{BAR}"/>')
    p.append(f'<line x1="0" y1="40.5" x2="{W}" y2="40.5" stroke="{EDGE}"/>')
    for i, c in enumerate([RED, "#2c2c31", "#2c2c31"]):
        p.append(f'<circle cx="{24 + i * 20}" cy="20" r="6" fill="{c}"/>')
    bar_title = "thominho@fsociety: ~ — zsh"
    p.append(mono(W / 2 - len(bar_title) * 13 * CW / 2, 25, 13, [(bar_title, GREY)]))

    X = 40
    s1 = 17
    prompt_w = seglen(PROMPT) * s1 * CW

    # $ whoami
    p.append(shown(mono(X, 86, s1, PROMPT), 0.2))
    line, t = typed(defs, X + prompt_w, 86, s1, [("whoami", WHITE)], 0.9, 0.11, 1,
                    cursor=(0.2, 1.75))
    p.append(line)

    # hello, friend.
    line, t = typed(defs, X, 120, 21, [("hello, friend.", WHITE)], 1.9, 0.09, 2,
                    cursor=(1.75, 3.3))
    p.append(line)

    # the name
    gdefs, gbody = glitch_layers(title["d"], X - 4, 250, 3.3, 5.5)
    defs += gdefs
    p.append(gbody)

    # what I do
    sub = [("full-stack developer", WHITE), ("  //  ", RED),
           ("websites & apps that work, on servers that don't go down", GREY)]
    line, t = typed(defs, X, 298, 16, sub, 3.9, 0.014, 3)
    p.append(line)
    sub_cs = [("full-stack vývojář", WHITE), ("  //  ", RED),
              ("weby a aplikace, které fungují, na serverech, které nespadnou", GREY)]
    line, t = typed(defs, X, 326, 16, sub_cs, t + 0.15, 0.014, 4)
    p.append(line)

    # prompt, waiting
    p.append(shown(mono(X, 374, s1, PROMPT), t + 0.3))
    p.append(cursor_at(X + prompt_w, 374, s1, t + 0.3))

    # tmux status bar
    sb, ts = 416, 13
    cw = ts * CW
    p.append(f'<rect y="{sb}" width="{W}" height="{H - sb}" fill="{BAR}"/>')
    p.append(f'<line x1="0" y1="{sb - .5}" x2="{W}" y2="{sb - .5}" stroke="{EDGE}"/>')
    tag = "fsociety"
    p.append(f'<rect y="{sb}" width="{len(tag) * cw + 28:.1f}" height="{H - sb}" fill="{RED}"/>')
    p.append(mono(14, sb + 23, ts, [(tag, "#0a0a0b")], weight="700"))
    wins = [("0:web*", WHITE), ("  1:servers  2:macos  3:windows", GREY)]
    p.append(mono(len(tag) * cw + 44, sb + 23, ts, wins))
    right = [("tomasmotl.cz", GREY), ("  │  ", DIM), ("uptime 15+ yrs", GREY)]
    p.append(mono(W - 18 - seglen(right) * cw, sb + 23, ts, right))

    body = (f'<g clip-path="url(#win)">{"".join(p)}{crt_overlay(W, H)}</g>'
            f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12" '
            f'fill="none" stroke="{EDGE}"/>')
    label = ("thominho@fsociety:~$ whoami — hello, friend. — Tomáš Motl, "
             "full-stack developer: websites & apps that work, on servers that don't go down. "
             "Full-stack vývojář: weby a aplikace, které fungují, na serverech, které nespadnou.")
    return doc(W, H, defs, body, label)


# ---------------------------------------------------------------- footer

def footer():
    W, H = 1000, 226
    defs = [crt_defs(W, H)]
    p = [f'<rect width="{W}" height="{H}" fill="{BG}"/>']
    X, s = 40, 17
    pw = seglen(PROMPT) * s * CW

    p.append(shown(mono(X, 48, s, PROMPT), 0.3))
    line, t = typed(defs, X + pw, 48, s, [("cat .plan", WHITE)], 1.0, 0.1, 11,
                    cursor=(0.3, 2.1))
    p.append(line)

    quote = [("when you see a good move, look for a better one.", WHITE)]
    line, t = typed(defs, X, 84, 18, quote, 2.2, 0.045, 12, cursor=(2.1, 5.0))
    p.append(line)
    p.append(shown(mono(X + (len(quote[0][0]) + 3) * 18 * CW, 84, 18,
                        [("# emanuel lasker", DIM)]), 4.8))
    quote_cs = [("když vidíš dobrý tah, hledej lepší.", GREY)]
    line, t = typed(defs, X, 114, 18, quote_cs, 5.0, 0.04, 15)
    p.append(line)

    p.append(shown(mono(X, 150, s, PROMPT), 6.6))
    line, t = typed(defs, X + pw, 150, s, [("exit", WHITE)], 7.3, 0.12, 13,
                    cursor=(6.6, 8.1))
    p.append(line)

    line, t = typed(defs, X, 186, 18, [("goodbye, friend.", RED)], 8.2, 0.08, 14,
                    cursor=(8.1, 9.8), cursor_color=RED)
    p.append(line)
    p.append(shown(mono(X + 19 * 18 * CW, 186, 14,
                        [("[connection to fsociety closed]", DIM)]), 9.8))

    body = (f'<g clip-path="url(#win)">{"".join(p)}{crt_overlay(W, H)}</g>'
            f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12" '
            f'fill="none" stroke="{EDGE}"/>')
    label = ("$ cat .plan — when you see a good move, look for a better one. "
             "(Emanuel Lasker) / Když vidíš dobrý tah, hledej lepší. — goodbye, friend.")
    return doc(W, H, defs, body, label)


# ---------------------------------------------------------------- sections

SECTIONS = {
    "eps1.0": ("eps1.0_", "hellofriend.mov"),
    "eps1.1": ("eps1.1_", "m4c0s-t00ls.app"),
    "eps1.2": ("eps1.2_", "pr1v4cy.ps1"),
    "eps1.3": ("eps1.3_", "s1de-qu3sts.exe"),
    "eps1.4": ("eps1.4_", "st4ck.yml"),
    "eps1.5": ("eps1.5_", "c0nt4ct.eml"),
}


def divider(pre, name):
    """Transparent, so it sits on GitHub's light and dark backgrounds alike."""
    W, H, s = 1000, 60, 22
    segs = [(pre, GREY), (name, RED)]
    end = seglen(segs) * s * CW
    body = (mono(0, 40, s, segs, weight="700") +
            f'<line x1="{end + 18:.1f}" y1="32.5" x2="{W}" y2="32.5" '
            f'stroke="{GREY}" stroke-opacity=".35"/>')
    return doc(W, H, [], body, pre + name)


# ---------------------------------------------------------------- cards

CARDS = [
    ("finder-address-bar", "swift", "macos",
     "An editable address bar for Finder, like the one in Windows Explorer. "
     "Type or paste a path, press Enter.",
     "Editovatelný adresní řádek pro Finder, jako ve Windows Exploreru. "
     "Napiš nebo vlož cestu a stiskni Enter."),
    ("unannoy", "shell", "macos",
     "Fixes 40+ macOS annoyances: Finder search, Spaces reordering, smart "
     "quotes, .DS_Store, Liquid Glass. One command, reversible, no sudo.",
     "Opraví 40+ otravností macOS: hledání ve Finderu, plochy, chytré "
     "uvozovky, .DS_Store, Liquid Glass. Jeden příkaz, vratné, bez sudo."),
    ("mostoken", "swift", "macos",
     "Two Macs, one computer: drag windows from one Mac to the other "
     "across the edge of the screen.",
     "Spojí dva Macy jako jeden počítač: přetahuj okna mezi nimi přes "
     "okraj obrazovky."),
    ("BrumlikAI", "swift", "macos",
     "Notes for the calls you take on your Mac: records both sides, "
     "transcribes, summarises, adds meetings and to-dos.",
     "Poznámky z hovorů na Macu: nahraje obě strany, přepíše, shrne "
     "a přidá schůzky do Kalendáře a úkoly do Připomínek."),
    ("windows-privacy-debloat", "powershell", "windows",
     "Turns off Windows 10/11 telemetry, Recall, Copilot data collection and "
     "ads, without weakening Defender, Firewall, UAC or updates.",
     "Vypne telemetrii Windows 10/11, Recall, sběr dat pro Copilot a reklamy, "
     "aniž by oslabil Defender, Firewall, UAC nebo aktualizace."),
    ("privacy-drift", "powershell", "windows",
     "Find out when Windows last changed your privacy settings, and whether "
     "an update did it. Read-only, no baseline needed.",
     "Zjistí, kdy Windows naposledy změnil nastavení soukromí a jestli to "
     "byla aktualizace. Jen čte, nic dalšího nepotřebuje."),
    ("even-g1-translator", "c", "g1 glasses",
     "Live translator for Even Realities G1 smart glasses, with ready-to-say "
     "replies and pronunciation. iPhone + Mac.",
     "Živý překladač pro chytré brýle Even Realities G1, s odpověďmi "
     "připravenými k vyslovení a výslovností. iPhone + Mac."),
    ("webos-game-translator", "javascript", "lg webos",
     "Live translated subtitles for console games on LG webOS TVs, "
     "translated offline on a Mac. No capture card.",
     "Živé přeložené titulky ke konzolovým hrám na televizích LG webOS, "
     "překládá se offline na Macu. Bez capture karty."),
    ("commandos-1080p-fix", "powershell", "windows",
     "Native 1080p, smooth mouse and clean map borders for Commandos: Behind "
     "Enemy Lines and Beyond the Call of Duty on Steam.",
     "Nativní 1080p, plynulá myš a čisté okraje mapy pro Commandos: Behind "
     "Enemy Lines a Beyond the Call of Duty ze Steamu."),
    ("bitcoin-pq-l2-analysis", "python", "research",
     "What a legacy signature sunset would do to pre-signed layer-2 "
     "contracts. Draft with reproducible measurements.",
     "Co by ukončení starých typů podpisů udělalo s předem podepsanými "
     "layer-2 kontrakty. Koncept s reprodukovatelnými měřeními."),
]


def card(i, name, lang, platform, desc, desc_cs):
    W, H = 480, 284
    wrap = lambda t: textwrap.wrap(t, 47, break_on_hyphens=False)
    en, cs = wrap(desc), wrap(desc_cs)
    assert len(en) <= 3 and len(cs) <= 3, (name, en, cs)
    p = [f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12" '
         f'fill="#0c0c0e" stroke="{EDGE}"/>']
    p.append(mono(28, 50, 18, [("~/", RED), (name, WHITE)], weight="700"))
    idx = f"0x{i:02x}"
    p.append(mono(W - 28 - len(idx) * 12 * CW, 49, 12, [(idx, DIM)]))
    y = 90
    for ln in en:
        p.append(mono(28, y, 14, [(ln, "#b4b9c1")]))
        y += 22
    y += 14
    for ln in cs:
        p.append(mono(28, y, 14, [(ln, "#7b8089")]))
        y += 22
    x, ty = 28, H - 44
    for k, label in enumerate([lang, platform]):
        tw = len(label) * 12 * CW + 18
        stroke, fill, color = (RED, "#e8232a1a", RED) if k == 0 else ("#3a3a40", "none", GREY)
        p.append(f'<rect x="{x}" y="{ty}" width="{tw:.1f}" height="24" rx="5" '
                 f'fill="{fill}" stroke="{stroke}"/>')
        p.append(mono(x + 9, ty + 16, 12, [(label, color)]))
        x += tw + 10
    p.append(f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="11" '
             f'fill="url(#scan)" opacity=".5"/>')
    defs = ['<pattern id="scan" width="4" height="3" patternUnits="userSpaceOnUse">'
            '<rect width="4" height="1" fill="#000" fill-opacity=".38"/></pattern>']
    return doc(W, H, defs, "".join(p), f"{name}: {desc} / {desc_cs}")


def main():
    (ASSETS / "cards").mkdir(parents=True, exist_ok=True)
    (ASSETS / "header.svg").write_text(header())
    (ASSETS / "footer.svg").write_text(footer())
    for key, (pre, name) in SECTIONS.items():
        (ASSETS / f"{key}.svg").write_text(divider(pre, name))
    for i, c in enumerate(CARDS, 1):
        (ASSETS / "cards" / f"{c[0]}.svg").write_text(card(i, *c))
    print("ok:", sorted(str(p.relative_to(ROOT)) for p in ASSETS.rglob("*.svg")))


if __name__ == "__main__":
    main()
