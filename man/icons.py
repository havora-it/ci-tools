#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Move the SVG icons that Material embeds as data: URLs in its stylesheets into files (CSP img-src 'self', no data:).

  icons.py SITE ...    writes <stylesheet folder>/icons/<hash>.svg and points the stylesheet there
"""
import hashlib
import re
import sys
import urllib.parse
from pathlib import Path

DATA = re.compile(r"""url\((['"]?)data:image/svg\+xml;charset=utf-8,(.*?)\1\)""", re.S)

count = 0
for site in sys.argv[1:]:
    for css in Path(site).rglob("*.css"):
        text = css.read_text(encoding="utf-8")

        def move(m):
            global count
            svg = urllib.parse.unquote(m.group(2)).replace('\\"', '"')
            name = hashlib.sha256(svg.encode()).hexdigest()[:12] + ".svg"
            (css.parent / "icons").mkdir(exist_ok=True)
            (css.parent / "icons" / name).write_text(svg, encoding="utf-8")
            count += 1
            return f'url("icons/{name}")'
        new = DATA.sub(move, text)
        if new != text:
            css.write_text(new, encoding="utf-8")
print(f"{count} icons moved to files")
