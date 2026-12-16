#!/usr/bin/env bash
set -euo pipefail

# Only promote the exact single child built from this run's original main.
[[ $GITHUB_REF == refs/heads/main ]]
[[ $GITHUB_EVENT_NAME == schedule || $GITHUB_EVENT_NAME == workflow_dispatch ]]
[[ $(git rev-parse HEAD) == "$SOURCE_SHA" ]]
[[ $(git show -s --format=%P HEAD) == "$GITHUB_SHA" ]]
remote=$(git ls-remote --exit-code origin refs/heads/main)
head=${remote%%[[:space:]]*}
if [[ $head == "$SOURCE_SHA" ]]; then
  # Retry after an atomic push succeeded but publishing the release failed.
  tag=$(git tag --points-at HEAD | grep -Ex 'v[0-9]+\.[0-9]+\.[0-9]+')
  [[ $tag != *$'\n'* ]]
else
  [[ $head == "$GITHUB_SHA" ]] || { echo 'main changed; start a fresh update' >&2; exit 1; }
  last=$(git tag | grep -Ex 'v[0-9]+\.[0-9]+\.[0-9]+' | sort -V | tail -1)
  tag=${last%.*}.$((10#${last##*.} + 1))
  git push --atomic origin "$SOURCE_SHA:refs/heads/main" "$SOURCE_SHA:refs/tags/$tag"
fi
echo "tag=$tag" >> "$GITHUB_OUTPUT"
