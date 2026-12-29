#!/usr/bin/env bash
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

level="${1:-}"
if [ -z "$level" ]; then
  read -rp "Release type (patch/minor/major): " level
fi

# Safety checks: ensure we are on an up-to-date main and git is clean
git fetch -q origin main --tags
[ "$(git branch --show-current)" = "main" ] || { echo "Run this on main."; exit 1; }
[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "Commit or stash your changes first."; exit 1; }
[ -z "$(git ls-files --others --exclude-standard docs/user-facing/docs docs/user-facing/versioned_docs docs/user-facing/versioned_sidebars)" ] || { echo "Untracked files in the docs would end up in, or be deleted from, the docs snapshots."; exit 1; }
[ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ] || { echo "main is not up to date with origin/main."; exit 1; }

last_tag=$(git describe --tags --abbrev=0 --match 'v*.*.*' | sed 's/^v//')
[ "$(cat VERSION)" = "$last_tag" ] || { echo "VERSION $(cat VERSION) is merged but not tagged yet: push the tag v$(cat VERSION) first."; exit 1; }
IFS=. read -r major minor patch <<< "$last_tag"
case "$level" in
  patch) patch=$((patch + 1)) ;;
  minor) minor=$((minor + 1)); patch=0 ;;
  major) major=$((major + 1)); minor=0; patch=0 ;;
  *) echo "Release type must be patch, minor or major."; exit 1 ;;
esac
version="$major.$minor.$patch"
if git rev-parse -q --verify "refs/heads/release/$version" >/dev/null || git ls-remote --exit-code --heads origin "release/$version" >/dev/null; then
  echo "release/$version already exists. Merge or delete it first."
  exit 1
fi

notes_file=docs/user-facing/docs/release-notes.md
# Link each unreleased entry without a PR link to the PR that last changed its line
linked_notes=$(git blame --line-porcelain "$notes_file" | awk -v url=https://github.com/conveyordata/data-product-portal/pull/ '
  /^summary / { pr = match($0, /\(#[0-9]+\)$/) ? substr($0, RSTART + 2, RLENGTH - 3) : ""; next }
  !/^\t/ { next }
  { line = substr($0, 2) }
  line ~ /^## / { unreleased = (line == "## Unreleased") }
  line ~ /^###? / { titled = 0 }
  line ~ /^#### / { titled = 1 }
  unreleased && (line ~ /^#### / || (line ~ /^- / && !titled)) && line !~ /\/pull\/[0-9]+/ {
    if (pr) line = line " ([#" pr "](" url pr "))"
    else print "No PR found for: " line > "/dev/stderr"
  }
  { print line }')
notes=$(awk '/^## / { if (p) exit; if ($0 == "## Unreleased") { p=1; next } } p && NF' <<< "$linked_notes")
[ -n "$notes" ] || { echo "No notes found under an exact '## Unreleased' heading in $notes_file."; exit 1; }

echo "Releasing $version with these notes:"
echo "$notes"
read -rp "Continue? (y/N) " answer
[ "$answer" = "y" ] || exit 1

git switch -c "release/$version"
trap 'git switch -fq main; git clean -fdq docs/user-facing/versioned_docs docs/user-facing/versioned_sidebars; git branch -Dq "release/$version"; echo "Release stopped, main is back as it was."' EXIT

echo "$version" > VERSION
cp VERSION backend/VERSION
./scripts/add_helm_version.sh
for dir in sdk backend plugins; do
  (cd "$dir" && poetry version "$version")
done
perl -pi -e "s/\"data-product-portal>=[^\"]*\"/\"data-product-portal>=$version\"/" plugins/pyproject.toml
(cd backend && poetry lock)
task openapi-spec:generate

printf '%s\n' "$linked_notes" > "$notes_file"
perl -pi -e "s/^## Unreleased\$/## Unreleased\n\n## $version/" "$notes_file"

docs_version="$major.$minor.x"
if [ "$level" = "patch" ]; then
  rsync -a --delete docs/user-facing/docs/ "docs/user-facing/versioned_docs/version-$docs_version/"
else
  (cd docs/user-facing && npm ci --ignore-scripts && npx docusaurus docs:version "$docs_version")
  perl -pi -e "s/lastVersion: \"[^\"]*\"/lastVersion: \"$docs_version\"/" docs/user-facing/docusaurus.config.ts
fi

git add -u
git add docs/user-facing/versions.json docs/user-facing/versioned_docs docs/user-facing/versioned_sidebars
git commit -m "chore: release $version"
git push -u origin "release/$version"
trap - EXIT
pr=$(gh pr create --title "chore: release $version" --label review:light --body "$(printf 'After merging, push the tag v%s to publish the release.\n\n%s\n' "$version" "$notes")") || {
  echo "release/$version is pushed but the PR could not be opened. Open it yourself: gh pr create --title \"chore: release $version\""
  exit 1
}
echo "$pr"
echo "After merging the PR, release it with: oid=\$(gh pr view $pr --json mergeCommit -q .mergeCommit.oid) && [ -n \"\$oid\" ] && git fetch origin && git tag v$version \"\$oid\" && git push origin v$version"
