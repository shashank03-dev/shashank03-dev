#!/usr/bin/env bash
# Redraws the burning number and replaces the single commit on the `views` branch.
# If the count can't be read, it stops and the last one stays up.
set -euo pipefail

root=$(git rev-parse --show-toplevel)
count=$(curl -fsS --retry 3 --max-time 20 "https://komarev.com/ghpvc/?username=shashank03-dev" |
  tr -d '\n' | grep -oE '>[0-9,]+<' | tail -1 | tr -dc '0-9')
[ -n "$count" ] || { echo "no count found"; exit 1; }

if git fetch -q origin views 2>/dev/null && [ "$(git log -1 --format=%s FETCH_HEAD)" = "$count views" ]; then
  echo "still $count"
  exit 0
fi

tmp=$(mktemp -d)
python3 "$root/scripts/views.py" "$count" "$tmp/views.gif"
blob=$(git hash-object -w "$tmp/views.gif")
tree=$(printf '100644 blob %s\tviews.gif\n' "$blob" | git mktree)
export GIT_AUTHOR_NAME="github-actions[bot]" GIT_AUTHOR_EMAIL="41898282+github-actions[bot]@users.noreply.github.com"
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
commit=$(git commit-tree "$tree" -m "$count views")
git push -q --force origin "$commit:refs/heads/views"
echo "now reads $count"
