#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Check a built handbook against the CSP of man.bashclub.org (default-src 'none'; script-src 'self'; style-src 'self';
# img-src 'self'; font-src 'self'; connect-src 'self'): no inline scripts or styles, no data: in CSS, nothing from
# other servers; project.json and redirects.caddy present. check.sh SITE
set -eu
d=$1
err=0
bad() { echo "FAIL $*"; err=1; }
for f in index.html 404.html project.json redirects.caddy search/search_index.json; do
    [ -f "$d/$f" ] || bad "$f missing"
done
f=$(grep -rlE '<script( type="text/javascript")?>' "$d" --include='*.html' || true)
[ -z "$f" ] || bad "inline script in: $(echo "$f" | head -n 3 | tr '\n' ' ')"
f=$(grep -rl '<style' "$d" --include='*.html' || true)
[ -z "$f" ] || bad "<style> in: $(echo "$f" | head -n 3 | tr '\n' ' ')"
f=$(grep -rlE ' style="' "$d" --include='*.html' || true)
[ -z "$f" ] || bad "style attribute in: $(echo "$f" | head -n 3 | tr '\n' ' ')"
f=$(grep -rl 'url(.\?data:' "$d" --include='*.css' || true)
[ -z "$f" ] || bad "data: URL in CSS: $(echo "$f" | head -n 3 | tr '\n' ' ')"
f=$(grep -rlE '(src|href)="(https?:)?//[^"]*\.(js|css|woff2?|ttf|png|svg|jpe?g)"|<img[^>]+src="(https?:)?//|fonts\.(googleapis|gstatic)\.com|cdn\.jsdelivr|unpkg\.com' "$d" \
    --include='*.html' --include='*.css' || true)
[ -z "$f" ] || bad "resource from another server in: $(echo "$f" | head -n 3 | tr '\n' ' ')"
python3 -c 'import json,sys; j=json.load(open(sys.argv[1])); sys.exit(0 if j.get("format")==1 and j.get("title") and j.get("summary") else 1)' \
    "$d/project.json" || bad "project.json without format 1, title, summary"
[ $err = 0 ] && echo "OK: $d"
exit $err
