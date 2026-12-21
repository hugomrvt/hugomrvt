#!/usr/bin/env python3
"""Build the link buttons that sit under the HUGO.CLI card.

Writes links/<name>-dark.svg and links/<name>-light.svg next to this file,
one pair per entry in LINKS. The README sets the four buttons side by side at
25% each, so together they span the same width as the card.

The buttons read like the card. Each one is a slash command with the address
it opens underneath, set in JetBrains Mono outlines and painted with the same
tokens. They do not move: the card and the contribution grid carry the motion.

Usage:
    pip install -r hugo-cli/requirements.txt
    python hugo-cli/links.py
"""

from __future__ import annotations

import html

from build import CELL, FONT, HERE, W, Glyphs, load_tokens, n, run

# What each button says and where it goes. The README holds the same hrefs.
LINKS = [
    ("site", "/site", "hugo.mourlev.at"),
    ("linkedin", "/linkedin", "in/hugomrvt"),
    ("radar", "/radar", "genairadar.substack.com"),
    ("stories", "/stories", "stories.mrvt.io"),
]

COUNT = len(LINKS)
GAP = 12                          # between two buttons, in px of the 846 column
SLOT = W / COUNT                  # width of one SVG: the README gives each 25%
BUTTON = (W - (COUNT - 1) * GAP) / COUNT
H = 64
RADIUS = 8
INSET = 16
COMMAND_BASELINE = 28
ADDRESS_BASELINE = 48
ADDRESS = 11.2                    # 0.7rem

PAINT = {
    "cv": ("canvas", "fill"),
    "fr": ("line.frame", "stroke"),
    "rs": ("surface.raised", "fill"),
    "s": ("text.strong", "fill"),
    "m": ("text.dim", "fill"),
    "a": ("accent.default", "fill"),
}


def css(theme: str) -> str:
    tokens = load_tokens(theme)
    rules = []
    for name, (path, prop) in PAINT.items():
        colour, alpha = tokens[path]
        rule = f"{prop}:{colour}" + (f";{prop}-opacity:{n(alpha)}" if alpha < 1 else "")
        rules.append(f".{name}{{{rule}}}")
    return "".join(rules)


def button(glyphs: Glyphs, index: int, command: str, address: str) -> str:
    # Each slot shifts its button a little, so the outer edges of the row meet
    # the card's edges and the gaps between buttons stay equal.
    x = index * (BUTTON + GAP) - index * SLOT
    box = f'x="{n(x + 0.5)}" y=".5" width="{n(BUTTON - 1)}" height="{H - 1}" rx="{RADIUS}"'
    left = x + INSET
    return (
        f'<rect class="cv fr" {box}/>'
        f'<rect class="rs" {box}/>'
        + run(glyphs, left, COMMAND_BASELINE, command[0], "a", weight=700)
        + run(glyphs, left + CELL, COMMAND_BASELINE, command[1:], "s")
        + run(glyphs, x + BUTTON - INSET - CELL, COMMAND_BASELINE, "↗", "m")
        + run(glyphs, left, ADDRESS_BASELINE, address, "m", size=ADDRESS)
    )


def main() -> None:
    out = HERE / "links"
    out.mkdir(exist_ok=True)
    for index, (name, command, address) in enumerate(LINKS):
        glyphs = Glyphs(FONT)
        body = button(glyphs, index, command, address)
        label = html.escape(f"{command[1:].capitalize()}, {address}")
        for theme in ("dark", "light"):
            svg = (
                f'<svg xmlns="http://www.w3.org/2000/svg" width="{n(SLOT)}" height="{H}" '
                f'viewBox="0 0 {n(SLOT)} {H}" role="img" aria-label="{label}">'
                f"<title>{label}</title>"
                f"<style>{css(theme)}</style>"
                f"<defs>{glyphs.defs()}</defs>{body}</svg>\n"
            )
            target = out / f"{name}-{theme}.svg"
            target.write_text(svg, encoding="utf-8")
            print(f"{target.relative_to(HERE.parent)}  {target.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
