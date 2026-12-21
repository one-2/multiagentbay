"""The logo: 3 original marks in brand/, and the 1 that is live. Python 3, standard library only.

To change the logo, set CHOICE to bay, link or sails. Then run python3 scripts/brand.py and commit brand/.
That run draws favicon.svg, favicon-32.png, apple-touch-icon.png, social-card.png and options.png.
The PNG files need a Chromium binary: set CHROME, or install one with `npx playwright install chromium`.
The build makes the header mark and the home page mark from CHOICE and copies the committed files.
"""
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

CHOICE = "bay"
OPTIONS = ("bay", "link", "sails")
FOLDER = Path(__file__).resolve().parents[1] / "brand"
FILES = ("favicon.svg", "favicon-32.png", "apple-touch-icon.png", "social-card.png")  # copied to the site root
SITE = "https://multiagentbay.org/"
NIGHT, INK, MUTED, BLUE = "#0d1117", "#f0f6fc", "#9198a1", "#4493f8"  # the dark colours of style.css
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif"  # used in style="..."

HEAD = (f'  <script>document.documentElement.classList.add("js")</script>\n'
        f'  <link rel="icon" href="favicon-32.png" sizes="32x32" type="image/png">\n'
        f'  <link rel="icon" href="favicon.svg" type="image/svg+xml">\n'
        f'  <link rel="apple-touch-icon" href="apple-touch-icon.png">\n'
        f'  <meta property="og:image" content="{SITE}social-card.png">\n'
        f'  <meta property="og:image:width" content="1200">\n'
        f'  <meta property="og:image:height" content="630">\n'
        f'  <meta name="twitter:card" content="summary_large_image">\n')


def shapes(name):
    """The inside of brand/<name>.svg, without comments."""
    text = (FOLDER / f"{name}.svg").read_text()
    inner = re.sub(r"<!--.*?-->", "", text[text.index(">") + 1:text.rindex("</svg>")], flags=re.S)
    return "".join(line.strip() for line in inner.splitlines())


def mark(css_class, size, name=CHOICE):
    """The mark as inline SVG. Its colour is the CSS colour of its place."""
    return (f'<svg class="{css_class}" viewBox="0 0 32 32" width="{size}" height="{size}" aria-hidden="true">'
            f"{shapes(name)}</svg>")


def icon(name, radius=7):
    """A blue mark on a dark tile, so that it reads on a light and on a dark tab bar."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="{radius}" fill="{NIGHT}"/>'
            f'<g transform="translate(3.2 3.2) scale(.8)" color="{BLUE}">{shapes(name)}</g></svg>\n')


def social_card(name):
    return (f'<body style="margin:0;width:1200px;height:630px;background:{NIGHT};color:{INK};font-family:{SANS};position:relative">'
            f'<div style="position:absolute;left:96px;top:190px;color:{BLUE}">{mark("m", 250, name)}</div>'
            f'<div style="position:absolute;left:408px;top:217px;font-size:92px;letter-spacing:-3px;line-height:1.1">Multi<i style="color:{BLUE}">Agent</i>Bay</div>'
            f'<div style="position:absolute;left:412px;top:345px;width:680px;font-size:34px;line-height:1.35;color:{MUTED}">'
            "Model cards on the multi-agent behaviour of frontier models.</div>"
            f'<div style="position:absolute;left:96px;bottom:56px;font-size:26px;color:{MUTED}">multiagentbay.org</div></body>')


def options_sheet():
    """All options side by side: large, in the header, and as a favicon at 32 and 16 px, on light and dark."""
    columns = []
    for name in OPTIONS:
        live = " (live)" if name == CHOICE else ""
        tile = icon(name).replace("<svg ", '<svg width="{0}" height="{0}" ', 1)
        panels = "".join(
            f'<div style="background:{back};color:{ink};padding:24px;border:1px solid #d1d9e0">'
            f'<div style="color:{accent};text-align:center">{mark("m", 180, name)}</div>'
            f'<div style="background:#1f2328;color:#fff;padding:14px;margin-top:20px;display:flex;gap:8px;align-items:center;font-size:18px;font-weight:600">'
            f'{mark("m", 22, name)}MultiAgentBay</div>'
            f'<div style="display:flex;gap:20px;align-items:center;margin-top:16px">{tile.format(32)}{tile.format(16)}{mark("m", 16, name)}</div></div>'
            for back, ink, accent in (("#ffffff", "#1f2328", "#0969da"), (NIGHT, INK, BLUE)))
        columns.append(f'<div style="width:300px"><h2 style="font-size:24px">{name}{live}</h2>{panels}</div>')
    return (f'<body style="margin:0;padding:24px;display:flex;gap:24px;width:max-content;background:#fff;color:#1f2328;font-family:{SANS}">'
            f'{"".join(columns)}</body>')


def chrome():
    found = os.environ.get("CHROME") or shutil.which("chromium") or shutil.which("google-chrome")
    cached = sorted(Path.home().glob(".cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell"))
    if not (found or cached):
        raise SystemExit("No Chromium found. Set CHROME to the path of a Chromium binary.")
    return found or str(cached[-1])


def shoot(html, out, width, height):
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "page.html"
        page.write_text(f'<!doctype html><meta charset="utf-8">{html}')
        subprocess.run([chrome(), "--headless", "--hide-scrollbars", "--force-device-scale-factor=1",
                        "--default-background-color=00000000", f"--window-size={width},{height}",
                        f"--screenshot={out}", page.as_uri()], check=True, capture_output=True, timeout=60)


def draw(folder=FOLDER, name=CHOICE):
    (folder / "favicon.svg").write_text(icon(name))
    for file, size, radius in (("favicon-32.png", 32, 7), ("apple-touch-icon.png", 180, 0)):
        image = icon(name, radius).replace("<svg ", f'<svg width="{size}" height="{size}" ', 1)
        shoot(f'<body style="margin:0">{image}', folder / file, size, size)
    shoot(social_card(name), folder / "social-card.png", 1200, 630)
    shoot(options_sheet(), folder / "options.png", 996, 800)


if __name__ == "__main__":
    draw()
    print(f"Drew brand/ for {CHOICE}")
