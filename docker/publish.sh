#!/usr/bin/env bash
set -euo pipefail

usage="usage: EXAM_SERVER=<ssh host> $0 <exam>/<subject>/<file>.yaml..."
server="${EXAM_SERVER:?$usage}"
[ $# -gt 0 ] || { echo "$usage" >&2; exit 1; }
app="$(cd "$(dirname "$0")/.." && pwd)"
content="$(cd "${CONTENT_DIR:-$app/../exam-content}" && pwd)"

for file in "$@"; do
    # The paths go into a command run on the server, so only plain names pass.
    [[ "$file" =~ ^[A-Za-z0-9._/-]+\.yaml$ && "$file" != *..* ]] || { echo "not a test path: $file" >&2; exit 1; }
    (cd "$app/backend" && uv run python -m app.cli check "$content/$file")
done

git -C "$content" fetch -q origin
if [ -n "$(git -C "$content" status --porcelain)" ] ||
    [ "$(git -C "$content" rev-parse HEAD)" != "$(git -C "$content" rev-parse '@{u}' 2>/dev/null)" ]; then
    echo "commit and push $content first: production gets only what is on GitHub" >&2
    exit 1
fi
commit="$(git -C "$content" rev-parse HEAD)"

remote="cd ~/exam-content && git fetch -q origin && git merge -q --ff-only $commit && cd ~/exam-simulator"
for file in "$@"; do
    remote+=" && docker compose exec -T api python -m app.cli import ../content/$file"
done
ssh "$server" "$remote"
