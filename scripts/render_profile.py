"""Render the profile's SVG panels from public GitHub data."""

import argparse
from base64 import b64encode
from collections import Counter, defaultdict
from datetime import date, timedelta
from html import escape
from html.parser import HTMLParser
import json
from math import cos, sin, tau
from pathlib import Path
from random import Random
import re
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "assets" / "dashboard"
ACCOUNT = "alrmlawy2004-a"
GLYPHS = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
}
PROJECTS = (
    ("mnist", "MNIST Autoencoder", "Digit reconstruction experiments", "TensorFlow / Keras", "pixels"),
    ("clinic", "Clinic Management", "Roles and file-based clinic data", "Java / Maven", "clinic"),
    ("activity", "Activity Recognition", "Sensor models with PCA and LDA", "Python / scikit-learn", "signal"),
    ("churn", "Customer Churn", "Logistic regression vs. trees", "Python / scikit-learn", "tree"),
    ("hdfs", "HDFS Block Loss", "Simulated replica loss", "Python / Jupyter", "network"),
    ("store", "Store Database", "Relational model and queries", "MySQL / SQL", "database"),
    ("tableau", "Video Game Sales", "Publisher and genre workbook", "Tableau", "bars"),
    ("landing", "Product Landing Page", "Responsive product interface", "HTML / CSS", "window"),
)
ICONS = {
    "window": 'M3 5h26v22H3zM3 11h26M8 8h1m3 0h1m4 8 4 3-4 3m-3-6-4 3 4 3',
    "pixels": 'M4 4h8v8H4zm16 0h8v8h-8zM4 20h8v8H4zm16 0h8v8h-8zM12 12l8 8m0-8-8 8',
    "clinic": 'M5 5h22v22H5zm6 11h10m-5-5v10',
    "signal": 'M3 17h5l4-9 6 16 4-10 3 3h4',
    "tree": 'M12 3h8v7h-8zM16 10v8m-8 4v-4h16v4M4 22h8v7H4zm16 0h8v7h-8z',
    "network": 'M12 3h8v8h-8zM3 22h8v7H3zm18 0h8v7h-8zM16 11v6m-9 5v-5h18v5',
    "database": 'M5 8c0-6 22-6 22 0s-22 6-22 0v16c0 6 22 6 22 0V8M5 16c0 6 22 6 22 0',
    "bars": 'M4 4v24h25M9 23v-5m6 5V12m6 11v-8m6 8V7',
}
STYLE = """
  :root {
    color-scheme: light dark;
    --bg: #101821; --tile: #172731; --edge: #31444e; --grid: #273b44;
    --text: #eff8f4; --muted: #b2c6c8; --primary: #6df4c7; --signal: #fac489;
    --level1: #216552; --level2: #298c71; --level3: #48bc96; --level4: #82ffcc;
    --c2: #bcbaff; --c3: #ffd39e; --c4: #7bcbfb; --c5: #f6a7c1; --c6: #b4d48e;
  }
  @media (prefers-color-scheme: light) {
    :root {
      --bg: #f0f7f4; --tile: #ffffff; --edge: #a7c4bc; --grid: #d2e5de;
      --text: #18362e; --muted: #3e625b; --primary: #00694f; --signal: #9a4c14;
      --level1: #91cab6; --level2: #54a889; --level3: #24866a; --level4: #005939;
      --c2: #5d51ac; --c3: #9d561b; --c4: #29688d; --c5: #9b4160; --c6: #587430;
    }
  }
  text { font-family: Consolas, 'Liberation Mono', monospace; }
  .pixel { transform-box: fill-box; transform-origin: center; animation: assemble 8s var(--d, 0ms) infinite both; }
  .soft { animation: shimmer 8s var(--d, 0ms) infinite both; }
  .pulse { animation: pulse 4s var(--d, 0ms) infinite both; }
  @keyframes assemble {
    0%, 100% { opacity: .66; transform: scale(.68); }
    14%, 86% { opacity: 1; transform: scale(1); }
  }
  @keyframes shimmer { 0%, 100% { opacity: .66; } 15%, 87% { opacity: 1; } }
  @keyframes pulse { 0%, 100% { opacity: .35; } 36%, 64% { opacity: 1; } }
  @media (prefers-reduced-motion: reduce) { .pixel, .soft, .pulse { animation: none; } }
"""
PORTRAIT_STYLE = """
  .portrait-tiles, .portrait-reveal, .portrait-line { --portrait-cycle: 15s; }
  .portrait-tiles { animation: assemble-portrait var(--portrait-cycle) ease-in-out var(--tile-delay) infinite both; }
  .portrait-reveal { animation: reveal-portrait var(--portrait-cycle) ease-in-out infinite; }
  .portrait-line {
    opacity: 0;
    animation: move-portrait-line var(--portrait-cycle) ease-in-out infinite,
      show-portrait-line var(--portrait-cycle) linear infinite;
  }
  @keyframes assemble-portrait {
    0% { opacity: 0; transform: translate(var(--tile-x), var(--tile-y)); }
    7% { opacity: .64; transform: translate(var(--tile-mid-x), var(--tile-mid-y)); }
    14% { opacity: 1; transform: translate(calc(var(--tile-x) * -.035), calc(var(--tile-y) * -.035)); }
    17%, 88% { opacity: 1; transform: translate(0, 0); }
    92%, 100% { opacity: 0; transform: translate(0, 0); }
  }
  @keyframes reveal-portrait {
    0%, 32%, 86%, 100% { width: 0; }
    55%, 68% { width: 232px; }
  }
  @keyframes move-portrait-line {
    0%, 32%, 86%, 100% { transform: translateX(0); }
    55%, 68% { transform: translateX(232px); }
  }
  @keyframes show-portrait-line {
    0%, 32%, 55%, 68%, 86%, 100% { opacity: 0; }
    35%, 51%, 72%, 82% { opacity: 1; }
  }
  @media (prefers-reduced-motion: reduce) {
    .portrait-tiles, .portrait-reveal, .portrait-line { animation: none; }
  }
"""


def color(name):
    return f"var(--{name})"


def rect(x, y, w, h, fill="tile", rx=3, stroke=None, css=None, delay=0):
    border = f' stroke="{color(stroke)}"' if stroke else ""
    animation = f' class="{css}" style="--d:{delay}ms"' if css else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{color(fill)}"{border}{animation}/>'


def text(x, y, value, size=20, fill="text", weight=400, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{color(fill)}" '
        f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>'
    )


def write_svg(name, label, width, height, body):
    art = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="label">\n'
        f'<title id="label">{escape(label)}</title><style>{STYLE}</style>\n'
        f'{rect(0.5, 0.5, width - 1, height - 1, "bg", 14, "edge")}\n'
        + "\n".join(body)
        + "\n</svg>\n"
    )
    ART.mkdir(parents=True, exist_ok=True)
    (ART / f"{name}.svg").write_text(art, encoding="utf-8")


def icon(name, x, y):
    return (
        f'<path transform="translate({x} {y})" d="{ICONS[name]}" fill="none" '
        f'stroke="{color("primary")}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
    )


def hero():
    luma = json.loads((ROOT / "scripts" / "profile-portrait.json").read_text(encoding="utf-8"))
    jpeg = b64encode((ROOT / "scripts" / "profile-portrait.jpg").read_bytes()).decode("ascii")
    body = [
        f"<style>{PORTRAIT_STYLE}</style>",
        '<defs>'
        '<clipPath id="portrait-frame"><rect x="26" y="26" width="232" height="232" rx="4"/></clipPath>'
        '<clipPath id="portrait-wipe"><rect class="portrait-reveal" x="26" y="26" width="232" height="232"/></clipPath>'
        '</defs>',
        rect(19, 19, 246, 246, "tile", 10, "edge"),
        '<g clip-path="url(#portrait-frame)">',
    ]
    tones = ("bg", "grid", "level1", "level2", "level3", "level4")
    rng = Random(1729)
    trajectories = [defaultdict(list) for _ in range(36)]
    for y, row in enumerate(luma):
        for x, shade in enumerate(row):
            tone = tones[min(shade * len(tones) // 256, len(tones) - 1)]
            trajectories[rng.randrange(len(trajectories))][tone].append(f"M{26 + 8 * x} {26 + 8 * y}h7v7h-7z")
    for index, palette in enumerate(trajectories):
        angle = tau * (index + rng.uniform(-.4, .4)) / len(trajectories)
        distance = rng.randint(33, 79)
        x, y = round(cos(angle) * distance), round(sin(angle) * distance)
        drift = rng.randint(-19, 19)
        mid_x = round(.37 * x - sin(angle) * drift)
        mid_y = round(.37 * y + cos(angle) * drift)
        delay = 25 * rng.randrange(45)
        body.append(
            f'<g class="portrait-tiles" style="--tile-delay:{delay}ms;--tile-x:{x}px;--tile-y:{y}px;'
            f'--tile-mid-x:{mid_x}px;--tile-mid-y:{mid_y}px">'
        )
        body.extend(f'<path d="{"".join(group)}" fill="{color(tone)}"/>' for tone, group in palette.items())
        body.append("</g>")
    body.extend((
        f'<image x="26" y="26" width="232" height="232" clip-path="url(#portrait-wipe)" '
        f'preserveAspectRatio="xMidYMid slice" href="data:image/jpeg;base64,{jpeg}"/>',
        rect(25, 26, 2, 232, "signal", 0, css="portrait-line"),
        "</g>",
    ))
    body.append(text(301, 49, f"@{ACCOUNT}", 21, "muted"))
    for letter_index, letter in enumerate("ALAA"):
        for y, row in enumerate(GLYPHS[letter]):
            for x, bit in enumerate(row):
                if bit == "1":
                    body.append(rect(302 + letter_index * 128 + x * 21, 70 + y * 15, 17, 12, "primary", 2, css="pixel", delay=letter_index * 150 + x * 43 + y * 40))
    body.extend((
        text(301, 204, "Salim Al Ramlawi", 30, weight=700),
        text(301, 234, "Intelligent Systems & Computer Engineering", 20, "muted"),
        text(301, 257, "Software / Machine Learning / Data", 17, "signal"),
    ))
    write_svg("hero", "Alaa Salim Al Ramlawi, Intelligent Systems and Computer Engineering", 900, 284, body)


def timeline():
    history = (
        ("train", "MNIST digit reconstruction with Keras"),
        ("classify", "Human activity and telecom churn"),
        ("build", "Java clinic workflows and data structures"),
        ("simulate", "Replicated block loss and storage reliability"),
        ("model", "Relational databases and web interfaces"),
    )
    body = [text(34, 39, "git log --graph", 24, "primary", 700), rect(42, 76, 2, 146, "grid", 1)]
    for i, (tag, label) in enumerate(history):
        y = 81 + 34 * i
        body += [
            rect(36, y - 11, 14, 14, "primary", css="pixel", delay=i * 140),
            text(68, y, tag, 19, "signal", 700),
            text(192, y, label, 22),
        ]
    write_svg("timeline", "Project and study timeline", 900, 245, body)


def stack():
    tools = (
        ("java", "Java"), ("python", "Python"), ("scikitlearn", "scikit-learn"), ("pandas", "pandas"),
        ("numpy", "NumPy"), ("mysql", "MySQL"), ("html5", "HTML"), ("css3", "CSS"),
    )
    body = []
    for i, (slug, label) in enumerate(tools):
        x = 20 + i % 4 * 218
        y = 19 + i // 4 * 78
        logo = (ROOT / "scripts" / "tool-logos" / f"{slug}.svg").read_bytes()
        encoded = b64encode(logo).decode("ascii")
        body += [
            rect(x, y, 205, 66, "tile", 8, "edge"),
            f'<rect x="{x + 10}" y="{y + 10}" width="46" height="46" rx="8" fill="#f8fbff" '
            f'stroke="{color("edge")}"/>',
            f'<image x="{x + 16}" y="{y + 16}" width="34" height="34" '
            f'href="data:image/svg+xml;base64,{encoded}"/>',
            text(x + 69, y + 41, label, 18 if label == "scikit-learn" else 19, weight=700),
        ]
    write_svg("stack", "Java, Python, scikit-learn, pandas, NumPy, MySQL, HTML and CSS", 900, 182, body)


def project_cards():
    for index, (slug, title, subtitle, tags, symbol) in enumerate(PROJECTS):
        body = [
            rect(17, 30, 49, 49, "tile", 8, "edge"),
            icon(symbol, 25, 38),
            f'<g class="soft" style="--d:{index * 135}ms">',
            text(78, 51, title, 26, "primary", 700),
            "</g>",
            text(78, 79, subtitle, 18),
            text(78, 109, tags, 17, "muted"),
        ]
        body += [rect(383 + k * 13, 18, 8, 8, "signal", 2, css="pulse", delay=index * 130 + k * 200) for k in range(3)]
        write_svg(f"project-{slug}", f"{title} — {subtitle} — {tags}", 435, 130, body)


def footer():
    body = [text(25, 33, "git push origin main", 21, "primary", 700)]
    for i in range(57):
        body.append(rect(27 + i * 15, 49, 10, 10, "level3", 2, css="pixel", delay=i * 28))
    write_svg("terminal", "Terminal-style footer", 900, 80, body)


class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.tooltips = {}
        self.tooltip = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "td" and {"id", "data-date", "data-level"} <= attrs.keys():
            self.days[attrs["id"]] = (date.fromisoformat(attrs["data-date"]), int(attrs["data-level"]))
        elif tag == "tool-tip" and (target := attrs.get("for")):
            self.tooltip = target
            self.tooltips[target] = []

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.tooltip = None

    def handle_data(self, data):
        if self.tooltip is not None:
            self.tooltips[self.tooltip].append(data)


def contribution_days(html):
    parser = CalendarParser()
    parser.feed(html)
    days = {}
    for key, (day, level) in parser.days.items():
        label = "".join(parser.tooltips.get(key, [])).strip()
        match = re.match(r"(No|[\d,]+) contributions? on\b", label)
        if not match or level not in range(5):
            raise ValueError(f"Unexpected calendar entry for {day.isoformat()}")
        value = match[1]
        days[day] = (0 if value == "No" else int(value.replace(",", "")), level)
    if not 350 <= len(days) <= 371 or (max(days) - min(days)).days + 1 != len(days):
        raise ValueError("GitHub did not return a complete contribution calendar")
    return days


def public(url):
    request = Request(url, headers={"User-Agent": f"{ACCOUNT}-public-profile-renderer", "Accept-Language": "en"})
    with urlopen(request, timeout=20) as response:
        return response.read().decode("utf-8")


def public_repositories():
    repos = []
    page = 1
    while True:
        batch = json.loads(public(f"https://api.github.com/users/{ACCOUNT}/repos?per_page=100&type=owner&page={page}"))
        repos.extend(batch)
        if len(batch) < 100:
            return repos
        page += 1


def stats(days, repos):
    contributions = sum(count for count, _ in days.values())
    active_days = sum(count > 0 for count, _ in days.values())
    streak = longest = 0
    for _, (count, _) in sorted(days.items()):
        streak = streak + 1 if count else 0
        longest = max(longest, streak)
    values = (
        ("Contributions", contributions), ("Public repos", len(repos)),
        ("Active days", active_days), ("Longest streak", f"{longest}d"),
    )
    body = [text(25, 42, "GitHub activity", 28, "primary", 700), text(26, 67, "Public GitHub data", 18, "muted")]
    for i, (label, value) in enumerate(values):
        x = 25 + i % 2 * 207
        y = 84 + i // 2 * 91
        body += [
            rect(x, y, 190, 77, "tile", 7, "edge"),
            text(x + 15, y + 23, label, 16, "muted"),
            text(x + 14, y + 61, f"{value:,}" if isinstance(value, int) else value, 34, weight=700),
            rect(x + 153, y + 45, 14, 14, "primary", css="pixel", delay=180 * i),
            rect(x + 170, y + 33, 9, 9, "level2", css="pixel", delay=180 * i + 120),
        ]
    body.append(rect(449, 27, 1, 221, "edge", 0))
    body.extend((
        text(484, 42, "Repository languages", 27, "primary", 700),
        text(485, 67, "Primary language by public repo", 18, "muted"),
    ))
    languages = Counter(repo["language"] for repo in repos if not repo["fork"] and repo["language"])
    ordered = sorted(languages.items(), key=lambda item: (-item[1], item[0].lower()))
    palette = ("primary", "c2", "c3", "c4", "c5", "c6", "muted")
    shown = ordered[:6]
    if len(ordered) > 6:
        shown.append(("Other", sum(n for _, n in ordered[6:])))
    for i, ((language, count), tone) in enumerate(zip(shown, palette)):
        y = 99 + 23 * i
        body += [
            text(485, y + 12, language, 17),
            text(860, y + 12, count, 17, "muted", anchor="end"),
        ]
        longest_bar = shown[0][1]
        for square in range(round(18 * count / longest_bar)):
            body.append(rect(670 + square * 9, y + 1, 7, 12, tone, 1.5, css="pixel", delay=60 * square + i * 80))
    if not shown:
        body.append(text(485, 109, "No language data", 18, "muted"))
    label = f"{contributions} contributions, {len(repos)} public repositories, {active_days} active days, longest streak {longest} days"
    write_svg("activity", label, 900, 270, body)


def heatmap(days):
    first, last = min(days), max(days)
    sunday = first - timedelta(days=(first.weekday() + 1) % 7)
    body = [text(25, 39, "Contribution history", 26, "primary", 700)]
    for day, (_, level) in sorted(days.items()):
        week, row = divmod((day - sunday).days, 7)
        x = 71 + 14 * week
        if day.day == 1 and 1 <= week <= 49:
            body.append(text(x, 67, day.strftime("%b"), 14, "muted"))
        if level == 0:
            body.append(rect(x, 79 + 14 * row, 11, 11, "grid", 2))
        else:
            body.append(rect(x, 79 + 14 * row, 11, 11, f"level{level}", 2, css="soft", delay=week * 54 + row * 37))
    for i, label in enumerate(("Mon", "Wed", "Fri")):
        body.append(text(25, 103 + i * 28, label, 14, "muted"))
    streak = 0
    end = last if days[last][0] else last - timedelta(days=1)
    while end in days and days[end][0]:
        streak += 1
        end -= timedelta(days=1)
    body += [
        text(25, 211, f"{first:%b %Y} – {last:%b %Y}", 16, "muted"),
        text(328, 211, f"Current streak: {streak}d", 16, "signal"),
        text(695, 211, "Less", 15, "muted"), text(831, 211, "More", 15, "muted"),
    ]
    for level in range(5):
        body.append(rect(742 + 17 * level, 199, 12, 12, f"level{level}" if level else "grid", 2))
    write_svg("contributions", "GitHub contribution calendar for the last 12 months", 900, 229, body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--activity-only", action="store_true")
    parser.add_argument("--calendar", type=Path, help="Local copy of the public GitHub calendar")
    parser.add_argument("--repos", type=Path, help="Local copy of the public repository list")
    args = parser.parse_args()
    calendar = args.calendar.read_text(encoding="utf-8") if args.calendar else public(f"https://github.com/users/{ACCOUNT}/contributions")
    repos = json.loads(args.repos.read_bytes()) if args.repos else public_repositories()
    days = contribution_days(calendar)
    stats(days, repos)
    heatmap(days)
    if not args.activity_only:
        hero()
        timeline()
        stack()
        project_cards()
        footer()


if __name__ == "__main__":
    main()
