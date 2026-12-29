#!/usr/bin/env bash
# Commits the generated files and pushes them to main. Usage: publish.sh "message" path...
# If main moved while this run was collecting, it starts again from the newest main and lays this run's files on top,
# so code and seed files that someone else changed are never overwritten.
set -euo pipefail
message="$1"; shift
git config user.name "career-hub-bot"
git config user.email "career-hub-bot@users.noreply.github.com"
keep="$(mktemp -d)"
have=(); for p in "$@"; do [ -e "$p" ] && have+=("$p"); done
tar -cf "$keep/files.tar" "${have[@]}"
for try in 1 2 3 4 5; do
  git fetch -q origin main
  git reset -q --hard origin/main
  for p in "$@"; do rm -rf -- "$p"; done
  tar -xf "$keep/files.tar"
  for p in "$@"; do git add -A -- "$p" 2>/dev/null || true; done     # a path that never existed is fine
  if git diff --cached --quiet; then echo "nothing new"; exit 0; fi
  git commit -q -m "$message"
  if [ "${DRY_RUN:-}" = "1" ]; then echo "test run, not pushed:"; git show --stat HEAD | tail -n 1; exit 0; fi
  if git push -q origin HEAD:main; then echo "pushed on try $try"; exit 0; fi
  sleep $((try * 5))
done
echo "::error::could not push after 5 tries"; exit 1
