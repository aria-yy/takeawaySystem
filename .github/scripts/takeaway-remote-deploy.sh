#!/usr/bin/env bash
# Run on the production host after the runner uploads frontend/dist.
# Usage: takeaway-remote-deploy.sh <git-sha>
set -euo pipefail

sha="${1:?git sha is required}"
if ! printf '%s' "${sha}" | grep -Eq '^[0-9a-f]{40}$'; then
  echo "git sha must be a 40-character lowercase hex commit id."
  exit 1
fi

repo="/home/ubuntu/takeawaySystem"
live="/home/ubuntu/takeaway-dist"
incoming="/home/ubuntu/takeaway-dist.incoming.${sha}"
stamp="$(date +%Y%m%d%H%M%S)"
backup="/home/ubuntu/takeaway-dist.bak-${stamp}"
saved_df="$(mktemp)"
dockerfile_dirty=0
dockerfile_replaced=0
live_moved=0

cleanup() {
  if [ "${dockerfile_dirty}" -eq 1 ] && [ "${dockerfile_replaced}" -eq 0 ] && [ -f "${saved_df}" ]; then
    cp -a "${saved_df}" "${repo}/backend/Dockerfile" || true
  fi
  if [ "${live_moved}" -eq 1 ] && [ ! -d "${live}" ] && [ -d "${backup}" ]; then
    mv "${backup}" "${live}" || true
  fi
  rm -f "${saved_df}"
}
trap cleanup EXIT

has_pip_mirror() {
  grep -Eq 'PIP_INDEX_URL|PIP_TRUSTED_HOST|--index-url|--trusted-host|[[:space:]]-i[[:space:]]+https?://' "$1"
}

restore_pip_mirror() {
  local saved="$1"
  local target="$2"

  if ! has_pip_mirror "${saved}"; then
    echo "Local Dockerfile had edits but no pip mirror markers; leaving the committed file."
    return 0
  fi
  if has_pip_mirror "${target}"; then
    echo "Checked-out Dockerfile already has pip mirror settings."
    return 0
  fi
  if ! command -v python3 >/dev/null 2>&1; then
    echo "python3 is required to re-apply the local pip mirror after a Dockerfile change."
    return 1
  fi

  python3 - "${saved}" "${target}" << 'PY'
import pathlib
import re
import sys

saved = pathlib.Path(sys.argv[1]).read_text()
target_path = pathlib.Path(sys.argv[2])
target = target_path.read_text()
pip_re = re.compile(r"^[ \t]*RUN[ \t]+pip[ \t]+install\b.*$", re.M)
flag_re = re.compile(
    r"(?:--index-url(?:=\S+|\s+\S+)|--trusted-host(?:=\S+|\s+\S+)|-i\s+\S+)"
)
extra = [
    line
    for line in saved.splitlines()
    if re.match(r"\s*(ARG|ENV)\s+PIP_(INDEX_URL|TRUSTED_HOST)\b", line)
]
saved_pip = pip_re.findall(saved)
target_pip = pip_re.findall(target)
new = target
for line in extra:
    if line not in new:
        new = pip_re.sub(line + "\n" + r"\g<0>", new, count=1)

# Keep the committed pip command. Only copy mirror flags from the local file.
if saved_pip and target_pip:
    flags = flag_re.findall(saved_pip[-1])
    if flags and not flag_re.search(target_pip[-1]):
        injected = target_pip[-1]
        needle = "pip install"
        at = injected.find(needle)
        if at != -1:
            insert_at = at + len(needle)
            injected = (
                injected[:insert_at] + " " + " ".join(flags) + injected[insert_at:]
            )
            new = new.replace(target_pip[-1], injected, 1)

if new != target:
    if not new.endswith("\n"):
        new += "\n"
    target_path.write_text(new)
    print("Reapplied the local pip mirror onto backend/Dockerfile.")
else:
    print("Committed Dockerfile already contains the local pip mirror.")
PY
}

echo "Deploying ${sha}"

if [ ! -f "${incoming}/index.html" ]; then
  echo "Uploaded dist is missing index.html."
  exit 1
fi
if grep -Eq '(src|href)="/(assets/|favicon\.svg|jiangwan\.svg)' "${incoming}/index.html"; then
  echo "Uploaded index still references root-absolute assets."
  exit 1
fi
grep -q 'src="/takeaway/assets/' "${incoming}/index.html"
grep -q 'href="/takeaway/' "${incoming}/index.html"

cd "${repo}"
prev_blob="$(git rev-parse HEAD:backend/Dockerfile)"
if ! git diff --quiet -- backend/Dockerfile || ! git diff --cached --quiet -- backend/Dockerfile; then
  dockerfile_dirty=1
  cp -a backend/Dockerfile "${saved_df}"
  echo "Saved uncommitted backend/Dockerfile before checkout."
fi

other_changes="$(git status --porcelain | grep -v 'backend/Dockerfile' || true)"
if [ -n "${other_changes}" ]; then
  echo "Refusing deploy: unexpected local changes in ${repo}."
  printf '%s\n' "${other_changes}"
  exit 1
fi

if [ "${dockerfile_dirty}" -eq 1 ]; then
  # Restore from HEAD, including the index. `git checkout -- file` leaves staged edits.
  git reset -q HEAD -- backend/Dockerfile
  git checkout -q HEAD -- backend/Dockerfile
fi

git fetch origin main
if ! git cat-file -e "${sha}^{commit}"; then
  echo "Fetched origin/main does not contain ${sha}."
  exit 1
fi
if ! git merge-base --is-ancestor "${sha}" origin/main; then
  echo "Commit ${sha} is not on origin/main."
  exit 1
fi
git checkout -B main "${sha}"
echo "Checked out $(git rev-parse --short HEAD) on main."

if [ "${dockerfile_dirty}" -eq 1 ]; then
  new_blob="$(git rev-parse HEAD:backend/Dockerfile)"
  if [ "${prev_blob}" = "${new_blob}" ]; then
    cp -a "${saved_df}" backend/Dockerfile
    echo "Restored local backend/Dockerfile; this commit did not change it."
  else
    restore_pip_mirror "${saved_df}" backend/Dockerfile
  fi
fi
dockerfile_replaced=1

# Production serves static files from host nginx. Rebuild only db + api
# so the 1.5 GB host never runs npm install or vite build.
# Named volume takeaway_pgdata is left intact; do not compose down -v.
docker compose up --build -d db api
docker compose ps db api

if [ -d "${live}" ]; then
  mv "${live}" "${backup}"
  live_moved=1
  echo "Moved live dist to ${backup}"
fi
if ! mv "${incoming}" "${live}"; then
  echo "Failed to activate the new dist; restoring backup if present."
  if [ -d "${backup}" ] && [ ! -d "${live}" ]; then
    mv "${backup}" "${live}"
    live_moved=0
  fi
  exit 1
fi
live_moved=0
echo "Activated ${live} from the uploaded dist."
