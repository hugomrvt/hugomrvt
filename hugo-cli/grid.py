#!/usr/bin/env python3
"""Build the animated contribution grid for the profile README.

Writes grid-dark.svg and grid-light.svg next to this file. The grid replays a
short HUGO.CLI command: /contributions is typed, the last twelve months print
one week per step from left to right, then the frame holds and today's cell
blinks like the card's caret.

Sources, all in this folder:

  contributions.json  the calendar, written by --fetch
  dark.tokens.json    colours, shared with the card
  light.tokens.json
  fonts/              JetBrains Mono, variable (SIL OFL 1.1)

Rules the output follows are the card's (see build.py): glyph outlines, CSS
keyframes in discrete steps, one looping animation, last frame shown when
motion is off. Cells use the accent at four opacities, the way GitHub uses its
four greens. GitHub decides the level of each day.

Usage:
    pip install -r hugo-cli/requirements.txt
    GITHUB_TOKEN=... python hugo-cli/grid.py --fetch    # refresh the data, then build
    python hugo-cli/grid.py                             # build from contributions.json
"""

from __future__ import annotations

import html
import json
import os
import sys
import urllib.request
from datetime import date

from build import (
    BLINK, CELL, FONT, HERE, PAD, RADIUS, REDUCED, SIZE, SMALL, TRACKING, W,
    Glyphs, at, group, line, load_tokens, n, run, width,
)

LOGIN = os.environ.get("GH_LOGIN", "hugomrvt")
DATA = HERE / "contributions.json"

LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
RAMP = (0.3, 0.55, 0.78, 1.0)       # accent opacity for levels 1 to 4

# --- Geometry (px) ----------------------------------------------------------
HEAD_BASELINE = 34
RULE = 54
MONTH_BASELINE = RULE + 1 + 22
GRID_TOP = MONTH_BASELINE + 9
GAP = 3
CELL_RADIUS = 2.5
CAP_SMALL = 0.73 * SMALL               # cap height of the uppercase labels
FOOT_GAP = 30                       # from the bottom of the grid to the footer baseline
BOTTOM = 20

# --- Timing (ms) ------------------------------------------------------------
START = 300                         # before the first key
KEY = 60
THINK = 260                         # between the last key and the first week
WEEK = 22                           # one column per step

PAINT = {
    "cv": ("canvas", "fill"),
    "fr": ("line.frame", "stroke"),
    "hl": ("line.hairline", "fill"),
    "s": ("text.strong", "fill"),
    "d": ("text.default", "fill"),
    "m": ("text.dim", "fill"),
    "f": ("text.faint", "fill"),
    "a": ("accent.default", "fill"),
    "at": ("accent.default", "stroke"),
}

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
  }
}
"""


# --- Data -------------------------------------------------------------------


def fetch() -> None:
    """Read the last year of contributions from the GraphQL API into DATA."""
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("--fetch needs GITHUB_TOKEN in the environment")
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "hugo-cli-grid"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if payload.get("errors"):
        raise SystemExit(f"GitHub API: {payload['errors']}")
    calendar = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = [
        [[d["date"], d["contributionCount"], LEVELS[d["contributionLevel"]]] for d in week["contributionDays"]]
        for week in calendar["weeks"]
    ]
    data = {"login": LOGIN, "total": calendar["totalContributions"], "weeks": weeks}
    # One week per line: the daily commit diffs stay readable.
    lines = ",\n    ".join(json.dumps(week, separators=(",", ":")) for week in weeks)
    DATA.write_text(
        f'{{\n  "login": "{LOGIN}",\n  "total": {data["total"]},\n  "weeks": [\n    {lines}\n  ]\n}}\n',
        encoding="utf-8",
    )
    print(f"{DATA.relative_to(HERE.parent)}  {data['total']} contributions, {len(weeks)} weeks")


def streaks(days: list[list]) -> tuple[int, int]:
    """Active days and the longest run of consecutive active days."""
    active = longest = current = 0
    for _, count, _ in days:
        if count:
            active += 1
            current += 1
            longest = max(longest, current)
        else:
            current = 0
    return active, longest


# --- Drawing ----------------------------------------------------------------


def css(theme: str) -> str:
    tokens = load_tokens(theme)
    rules = []
    for name, (path, prop) in PAINT.items():
        colour, alpha = tokens[path]
        rule = f"{prop}:{colour}" + (f";{prop}-opacity:{n(alpha)}" if alpha < 1 else "")
        rules.append(f".{name}{{{rule}}}")
    colour, _ = tokens["accent.default"]
    for level, alpha in enumerate(RAMP, start=1):
        rules.append(f".l{level}{{fill:{colour};fill-opacity:{n(alpha)}}}")
    colour, alpha = tokens["line.hairline"]
    rules.append(f".l0{{fill:{colour};fill-opacity:{n(alpha)}}}")
    return "".join(rules)


def compose(data: dict, glyphs: Glyphs) -> tuple[str, float, str, str]:
    weeks = data["weeks"]
    days = [day for week in weeks for day in week]
    total = data["total"]
    active, longest = streaks(days)

    inner = W - 2 * PAD
    cols = len(weeks)
    cell = (inner - (cols - 1) * GAP) / cols
    pitch = cell + GAP
    grid_bottom = GRID_TOP + 7 * cell + 6 * GAP
    foot = grid_bottom + FOOT_GAP
    height = round(foot + BOTTOM)

    command = "/contributions"
    t_keys = [START + i * KEY for i in range(len(command))]
    t_print = t_keys[-1] + THINK
    t_done = t_print + cols * WEEK

    out = [f'<rect class="cv fr" x=".5" y=".5" width="{W - 1}" height="{height - 1}" rx="{RADIUS}"/>']

    # Prompt and command, typed. The flag and the total come with the output.
    out.append(run(glyphs, PAD, HEAD_BASELINE, "❯", "a", weight=700))
    out.append(run(glyphs, PAD + 2 * CELL, HEAD_BASELINE, command, "s", each=[at(t) for t in t_keys]))
    flag = " --last 12 months"
    out.append(run(glyphs, PAD + (2 + len(command)) * CELL, HEAD_BASELINE, flag, "m", motion=at(t_print)))
    figure, label = f"{total:,}", " contributions"
    right = W - PAD - width(figure + label)
    out.append(group(
        run(glyphs, right, HEAD_BASELINE, figure, "s", weight=700)
        + run(glyphs, right + width(figure), HEAD_BASELINE, label, "m"),
        at(t_print),
    ))
    out.append(f'<rect class="hl" x="{PAD}" y="{RULE}" width="{inner}" height="1"/>')

    # Weeks, left to right. A month is named above its first full week.
    last_label = -4
    previous_month = None
    for c, week in enumerate(weeks):
        x = PAD + c * pitch
        parts = []
        first = date.fromisoformat(week[0][0])
        month = first.month
        if month != previous_month and c - last_label >= 4 and (c > 0 or first.day <= 7):
            parts.append(run(glyphs, x, MONTH_BASELINE, first.strftime("%b").upper(), "f",
                             size=SMALL, tracking=TRACKING))
            last_label = c
        previous_month = month
        for day, _count, level in week:
            row = date.fromisoformat(day).isoweekday() % 7      # Sunday on top, as on GitHub
            parts.append(
                f'<rect class="l{level}" x="{n(x)}" y="{n(GRID_TOP + row * pitch)}" '
                f'width="{n(cell)}" height="{n(cell)}" rx="{CELL_RADIUS}"/>'
            )
        out.append(group("".join(parts), at(t_print + c * WEEK)))

    # Today, outlined and blinking once the grid is printed.
    today, _, _ = weeks[-1][-1]
    row = date.fromisoformat(today).isoweekday() % 7
    x, y = PAD + (cols - 1) * pitch, GRID_TOP + row * pitch
    out.append(group(
        f'<rect class="at k" fill="none" style="animation-delay:{t_done}ms" x="{n(x - 1.5)}" y="{n(y - 1.5)}" '
        f'width="{n(cell + 3)}" height="{n(cell + 3)}" rx="{CELL_RADIUS + 1}" stroke-width="1"/>',
        at(t_done),
    ))

    # Footer: what the grid adds up to, and the legend.
    unit = "day" if longest == 1 else "days"
    stats = [("s", str(active)), ("m", " active days · longest streak "), ("s", str(longest)), ("m", f" {unit}")]
    swatch = SIZE * 0.8
    legend_w = width("LESS", SMALL, TRACKING) + 8 + 5 * swatch + 4 * 3 + 8 + width("MORE", SMALL, TRACKING)
    lx = W - PAD - legend_w
    legend = run(glyphs, lx, foot, "LESS", "f", size=SMALL, tracking=TRACKING)
    sx = lx + width("LESS", SMALL, TRACKING) + 8
    for level in range(5):
        legend += (f'<rect class="l{level}" x="{n(sx + level * (swatch + 3))}" y="{n(foot - CAP_SMALL / 2 - swatch / 2)}" '
                   f'width="{n(swatch)}" height="{n(swatch)}" rx="2"/>')
    legend += run(glyphs, sx + 5 * swatch + 4 * 3 + 8, foot, "MORE", "f", size=SMALL, tracking=TRACKING)
    out.append(group(line(glyphs, PAD, foot, stats) + legend, at(t_done)))

    alt = f"{total:,} contributions in the last 12 months, {active} active days, longest streak {longest} days."
    motion = (
        ".o{animation:o linear}"
        f".k{{animation:k {BLINK} step-end infinite}}"
        "@keyframes o{from{opacity:0}to{opacity:0}}"
        "@keyframes k{50%{opacity:0}}"
    )
    return "".join(out), height, motion, alt


def render(theme: str, glyphs: Glyphs, body: str, height: float, motion: str, alt: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" viewBox="0 0 {W} {height}" '
        'role="img" aria-labelledby="t d">'
        f'<title id="t">Contributions</title><desc id="d">{html.escape(alt)}</desc>'
        f"<style>{css(theme)}{motion}{REDUCED}</style>"
        f"<defs>{glyphs.defs()}</defs>{body}</svg>\n"
    )


def main() -> None:
    if "--fetch" in sys.argv[1:]:
        fetch()
    if not DATA.exists():
        raise SystemExit(f"{DATA.name} is missing: run with --fetch first")
    data = json.loads(DATA.read_text(encoding="utf-8"))
    glyphs = Glyphs(FONT)
    body, height, motion, alt = compose(data, glyphs)
    for theme in ("dark", "light"):
        target = HERE / f"grid-{theme}.svg"
        target.write_text(render(theme, glyphs, body, height, motion, alt), encoding="utf-8")
        print(f"{target.relative_to(HERE.parent)}  {target.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
