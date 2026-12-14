#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
out="${1:-_build}"
for section in root en ja; do
    lang="$section"
    dest="$out/html/$section"
    if [[ "$section" == root ]]; then
        lang=en
        dest="$out/html"
    fi
    python3 -m sphinx -W -b html -c . -D language="$lang" \
        -d "$out/doctrees/$section" "$lang" "$dest"
done
touch "$out/html/.nojekyll"
