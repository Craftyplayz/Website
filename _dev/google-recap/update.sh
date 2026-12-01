#!/usr/bin/env bash
# Rebuild one person's Google recap stats and upload them to /private/google/<name>/ on the live site.
# Usage: bash _dev/google-recap/update.sh <unzipped Takeout folder> <name>
# data.js is gitignored (public repo), so deploy.sh never sends it; this script is the only way up.
set -euo pipefail
cd "$(dirname "$0")"
[ -d "${1:-}" ] && [ -n "${2:-}" ] || { echo "Usage: bash $0 <unzipped Takeout folder> <name>"; exit 1; }
py -I build.py "$1" "$2"
ssh -i ~/.ssh/ionos -o BatchMode=yes u112162320@access961561004.webspace-data.io \
  "mkdir -p Craftyplayz.com/private/google/$2 && cat > Craftyplayz.com/private/google/$2/data.js" < "../../private/google/$2/data.js"
echo "Uploaded. Check https://www.craftyplayz.com/private/google/$2/"
