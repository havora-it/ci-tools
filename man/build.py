#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the handbook of a bashclub project as a static site for man.bashclub.org (MkDocs + Material).

  build.py --source docs/handbuch --project zsync --out build/man [--site-url URL] [--share NAME ...] [--work DIR]

The source is the handbook as it is kept in the repositories (Git is the source):
  _collection.md                      start page; its header title is the name of the handbook
  NN-section/_index.md                page of a section
  NN-section/NN-article.md            articles, in the order of the numbers
Every file starts with a header (--- title: … ---). The numbers only give the order, the addresses leave them out
(01-konzept/02-architektur.md -> /konzept/architektur/), so renumbering keeps the links.

Written to --out: the site, project.json (for the overview of man.bashclub.org) and redirects.caddy (old addresses of
docs.bashclub.org -> new pages, from the header field outline: and the shares given with --share).
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
KOFI_URL = "https://ko-fi.com/A0A1J73JR"
LINK = re.compile(r"\]\((?!https?://|#|mailto:)([^)#\s]+\.md)(#[^)\s]*)?\)")
FENCE = re.compile(r"\s*(```|~~~)")
BLOCK_START = re.compile(r"\s*([-*+] |\d+\. |\||#|:::|>|```|---$)")
NOTICE = {"info": "info", "warning": "warning", "tip": "tip", "success": "success", "danger": "danger", "note": "note"}


def fail(text):
    sys.exit(f"build.py: {text}")


def read(path):
    """header (dict) and text of a page"""
    with open(path, encoding="utf-8") as f:
        content = f.read()
    m = re.match(r"---\n(.*?)\n---\n", content, re.S)
    if not m:
        fail(f"{path}: no header (--- title: … ---)")
    head = {}
    for line in m.group(1).splitlines():
        key, _, value = line.partition(":")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        head[key.strip()] = value
    if not head.get("title"):
        fail(f"{path}: no title")
    return head, content[m.end():].lstrip("\n")


def slug(name):
    """file or folder name without number and .md"""
    return re.sub(r"^\d+-", "", re.sub(r"\.md$", "", name))


def pages(source):
    """(source path, target path in docs, section title or None) in the order of the handbook"""
    start = os.path.join(source, "_collection.md")
    if not os.path.isfile(start):
        fail(f"{source}: no _collection.md")
    result = [(start, "index.md")]
    for section in sorted(d for d in os.listdir(source) if re.match(r"\d+-", d) and os.path.isdir(os.path.join(source, d))):
        index = os.path.join(source, section, "_index.md")
        if not os.path.isfile(index):
            fail(f"{section}: no _index.md")
        result.append((index, f"{slug(section)}/index.md"))
        for name in sorted(n for n in os.listdir(os.path.join(source, section)) if re.match(r"\d+-.*\.md$", n)):
            result.append((os.path.join(source, section, name), f"{slug(section)}/{slug(name)}.md"))
    targets = [t for _, t in result]
    double = {t for t in targets if targets.count(t) > 1}
    if double:
        fail(f"two pages with the same address (only the number differs): {', '.join(sorted(double))}")
    return result


def notices(text):
    """:::info … ::: (Outline) -> admonitions of Material (!!! info "" with the text indented)"""
    out, kind, fence = [], None, False
    for line in text.split("\n"):
        if FENCE.match(line):
            fence = not fence
        m = None if fence else re.fullmatch(r":::\s*([a-z]*)\s*", line)
        if m and kind is None and m.group(1):
            kind = NOTICE.get(m.group(1), "note")
            out.append(f'!!! {kind} ""')
            out.append("")
        elif m and kind is not None and not m.group(1):
            kind = None
            out.append("")
        elif kind is not None:
            out.append("    " + line if line.strip() else "")
        else:
            out.append(line)
    if kind is not None:
        fail("::: without end")
    return "\n".join(out)


def bold_lines(text):
    """a line that is bold as a whole (a message in the reference) stays a paragraph of its own"""
    out, fence = [], False
    for line in text.split("\n"):
        if FENCE.match(line):
            fence = not fence
        prev = out[-1] if out else ""
        if (not fence and line.strip() and re.fullmatch(r"\s*\*\*.*\*\*\s*", prev) and not BLOCK_START.match(line)):
            out.append("")
        out.append(line)
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--source", default="docs/handbuch")
    p.add_argument("--project", required=True, help="folder on man.bashclub.org, e.g. zsync")
    p.add_argument("--out", required=True)
    p.add_argument("--site-url", help="default https://man.bashclub.org/<project>/")
    p.add_argument("--overview-url", help="way back to the overview of all handbooks (first entry of the navigation)"
                   ", default the folder above --site-url; empty: none")
    p.add_argument("--share", action="append", default=[], help="name of an Outline share of this handbook (/s/<name>)")
    p.add_argument("--branch", default="main", help="branch for the links to the source of each page")
    p.add_argument("--work", help="keep the generated MkDocs project here (for debugging)")
    a = p.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", a.project):
        fail("--project: lowercase letters, digits and -")
    source = os.path.abspath(a.source)
    site_url = (a.site_url or f"https://man.bashclub.org/{a.project}/").rstrip("/") + "/"
    out = os.path.abspath(a.out)
    overview_url = urllib.parse.urljoin(site_url, "../") if a.overview_url is None else a.overview_url

    def git(*args):
        r = subprocess.run(["git", "-C", source, *args], capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else ""
    top = git("rev-parse", "--show-toplevel") or source
    handbook_rel = os.path.relpath(source, top)
    remote = git("remote", "get-url", "origin")
    server = os.environ.get("GITHUB_SERVER_URL", "https://code.bashclub.org").rstrip("/")
    repository = os.environ.get("GITHUB_REPOSITORY") or re.sub(r"^.*[:/]([^/]+/[^/]+?)(\.git)?$", r"\1", remote)
    repo_url = f"{server}/{repository}" if repository else ""
    branch = a.branch
    raw_prefix = f"{repo_url}/raw/branch/" if repo_url else None

    work = os.path.abspath(a.work) if a.work else tempfile.mkdtemp(prefix="man-")
    docs = os.path.join(work, "docs")
    shutil.rmtree(docs, ignore_errors=True)
    os.makedirs(os.path.join(docs, "assets"))
    order = pages(source)
    target_of = {os.path.normpath(s): t for s, t in order}
    title, summary, nav, redirects = None, "", [], []
    for src, target in order:
        head, text = read(src)
        if re.match(r"# ", text):
            fail(f"{os.path.relpath(src, source)}: the text must not start with a heading of the first level")
        where = os.path.dirname(target)

        def rel_to(path):
            return os.path.relpath(path, where or ".").replace(os.sep, "/")

        def link(m):
            dest = os.path.normpath(os.path.join(os.path.dirname(src), m.group(1)))
            if dest not in target_of:
                fail(f"{os.path.relpath(src, source)}: link to a missing page {m.group(1)}")
            return f"]({rel_to(target_of[dest])}{m.group(2) or ''})"

        def image(m):
            name = m.group(1)
            path = os.path.join(source, name)
            if not os.path.isfile(path):
                fail(f"{os.path.relpath(src, source)}: picture {name} not in {handbook_rel}")
            shutil.copy(path, os.path.join(docs, "assets", os.path.basename(name)))
            return rel_to(f"assets/{os.path.basename(name)}")

        text = LINK.sub(link, text)
        if raw_prefix:
            text = re.sub(re.escape(raw_prefix) + r"[^/)\s]+/" + re.escape(handbook_rel) + r"/([^)\s]+)", image, text)
        text = bold_lines(notices(text)).rstrip("\n") + "\n"
        if target != "index.md":
            kofi = os.path.join(source, "kofi-block.png")
            if os.path.isfile(kofi):
                shutil.copy(kofi, os.path.join(docs, "assets", "kofi-block.png"))
                text += (f'\n<div class="man-kofi" markdown>\n[![Unterstützen auf Ko-fi]({rel_to("assets/kofi-block.png")})]'
                         f"({KOFI_URL})\n</div>\n")
        if repo_url:
            path = f"{handbook_rel}/{os.path.relpath(src, source)}"
            text += (f"\n*Quelle dieser Seite: [{path}]({repo_url}/src/branch/{branch}/{path}). Änderungen bitte dort, "
                     "diese Seite wird daraus erzeugt.*\n{: .man-source }\n")
        os.makedirs(os.path.join(docs, where), exist_ok=True)
        with open(os.path.join(docs, target), "w", encoding="utf-8") as f:
            f.write(f"# {head['title']}\n\n{text}")
        # navigation: start page, then each section with its page and articles
        if target == "index.md":
            title = head["title"]
            first = re.split(r"\n\s*\n", text.strip())[0]
            summary = re.sub(r"\s+", " ", re.sub(r"[*_`]|\[([^\]]*)\]\([^)]*\)", r"\1", first)).strip()
            # the overview needs a short text: the first sentences up to about 200 characters
            short = ""
            for sentence in re.split(r"(?<=[.!?])\s+", summary):
                if short and len(short) + len(sentence) > 200:
                    break
                short += (" " if short else "") + sentence
            summary = short
            nav.append({head["title"]: target})
        elif target.endswith("/index.md"):
            nav.append({head["title"]: [target]})
        else:
            list(nav[-1].values())[0].append({head["title"]: target})
        # old address in Outline: /doc/<slug>-<id> or /collection/<slug>-<id>
        if head.get("outline"):
            m = re.search(r"/(doc|collection)/(?:[^/]*-)?([A-Za-z0-9]{10})/?$", head["outline"])
            if not m:
                fail(f"{os.path.relpath(src, source)}: outline: {head['outline']} is not an Outline address")
            page = "" if target == "index.md" else re.sub(r"(index)?\.md$", "", target).rstrip("/") + "/"
            redirects.append((m.group(1), m.group(2), site_url + urllib.parse.quote(page)))

    def q(value):
        return json.dumps(value, ensure_ascii=False)

    def nav_yaml(items, indent):
        lines = []
        for item in items:
            for key, value in item.items():
                if isinstance(value, list):
                    lines.append(f"{indent}- {q(key)}:")
                    for v in value:
                        if isinstance(v, str):
                            lines.append(f"{indent}    - {q(v)}")
                        else:
                            lines += nav_yaml([v], indent + "    ")
                else:
                    lines.append(f"{indent}- {q(key)}: {q(value)}")
        return lines

    logo = os.path.join(source, "logo-bashclub.png")
    if os.path.isfile(logo):
        shutil.copy(logo, os.path.join(docs, "assets", "logo.png"))
    config = [
        f"site_name: {q(title)}",
        f"site_url: {q(site_url)}",
        f"site_dir: {q(out)}",
        "docs_dir: docs",
        *( [f"repo_url: {q(repo_url)}", f"repo_name: {q(repository)}", "edit_uri: ''"] if repo_url else [] ),
        "theme:",
        "  name: material",
        f"  custom_dir: {q(os.path.join(HERE, 'theme'))}",
        "  language: de",
        "  font: false",
        *( ["  logo: assets/logo.png", "  favicon: assets/logo.png"] if os.path.isfile(logo) else [] ),
        "  features: [navigation.footer, navigation.indexes, navigation.sections, navigation.top, toc.follow,",
        "             search.highlight, content.code.copy]",
        "  palette:",
        "    - media: '(prefers-color-scheme)'",
        "      toggle: {icon: material/brightness-auto, name: 'Hell'}",
        "    - media: '(prefers-color-scheme: light)'",
        "      scheme: default",
        "      primary: blue grey",
        "      toggle: {icon: material/brightness-7, name: 'Dunkel'}",
        "    - media: '(prefers-color-scheme: dark)'",
        "      scheme: slate",
        "      primary: blue grey",
        "      toggle: {icon: material/brightness-4, name: 'Automatisch'}",
        "extra_css: [assets/man/man.css]",
        "extra: {generator: false}",
        "plugins:",
        "  - search: {lang: de}",
        "markdown_extensions:",
        "  - admonition",
        "  - attr_list",
        "  - md_in_html",
        "  - tables: {use_align_attribute: true}",
        "  - toc:",
        "      permalink: true",
        "      slugify: !!python/object/apply:pymdownx.slugs.slugify {kwds: {case: lower}}",
        "  - pymdownx.highlight: {anchor_linenums: false}",
        "  - pymdownx.superfences",
        "  - pymdownx.inlinehilite",
        "validation:",
        "  links: {not_found: warn, absolute_links: info, unrecognized_links: warn, anchors: warn}",
        "nav:",
        *nav_yaml(([{"← Alle Handbücher": overview_url}] if overview_url else []) + nav, "  "),
    ]
    with open(os.path.join(work, "mkdocs.yml"), "w", encoding="utf-8") as f:
        f.write("\n".join(config) + "\n")
    shutil.rmtree(out, ignore_errors=True)
    r = subprocess.run(["mkdocs", "build", "--strict", "-q", "-f", os.path.join(work, "mkdocs.yml")])
    if r.returncode:
        fail(f"mkdocs build failed (project kept in {work})")
    # not delivered: source maps, sitemap; icons of the stylesheets as files (CSP img-src 'self', no data:)
    for root, _, files in os.walk(out):
        for name in files:
            if name.endswith(".map") or name.startswith("sitemap.xml"):
                os.remove(os.path.join(root, name))
    subprocess.run([sys.executable, os.path.join(HERE, "icons.py"), out], check=True)
    stamp = git("log", "-1", "--format=%cI") or datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    with open(os.path.join(out, "project.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "title": title, "summary": summary, "repo": repo_url, "updated": stamp}, f,
                  ensure_ascii=False)
        f.write("\n")
    name = re.sub(r"[^A-Za-z0-9]", "_", a.project)
    lines = [f"# {a.project}: old addresses of docs.bashclub.org (Outline) -> man.bashclub.org, generated by build.py"]
    for kind, oid, url in redirects:
        if kind == "doc":
            regexp = rf"^/(s/[^/]+/)?doc/([^/]*-)?{oid}/?$"
        else:
            regexp = rf"^/collection/([^/]*-)?{oid}(/.*)?$"
        lines += [f"@{name}_{oid} path_regexp {regexp}", f"redir @{name}_{oid} {url} 301"]
    for share in a.share:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", share):
            fail(f"--share {share}: not a share name")
        lines += [f"@{name}_share_{re.sub(r'[^A-Za-z0-9]', '_', share)} path_regexp ^/s/{re.escape(share)}/?$",
                  f"redir @{name}_share_{re.sub(r'[^A-Za-z0-9]', '_', share)} {site_url} 301"]
    with open(os.path.join(out, "redirects.caddy"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    if not a.work:
        shutil.rmtree(work)
    print(f"{len(order)} pages, {len(redirects)} redirects -> {out}")


if __name__ == "__main__":
    main()
