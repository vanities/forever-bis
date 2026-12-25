#!/usr/bin/env bash
# Sim builds on this machine and publish them to the site (the private repo, then Vercel), one build at a time.
# systemd/forever-bis-sim.timer runs it every night.
#
#   tools/sim-local.sh                          every build that needs a re-sim
#   tools/sim-local.sh shadow-priest            just this build (a comma list works), re-simmed even if up to date
#   tools/sim-local.sh shadow-priest raid,preraid   only those sets of it; its other sets are kept as they were
#
#   QUICK=1       a rough pass while testing: 3,000 iterations a sim instead of up to 20,000 (the page says so)
#   CORES=8-15    keep the sims on these CPU cores, so a game on the others stays smooth
#   NO_PUBLISH=1  sim and write the pages into the site folder, but don't commit, push or deploy
#   SITE_REPO_DIR where the site repo is checked out (default ~/forever-bis-site)
set -euo pipefail
cd "$(dirname "$0")/.."
SITE=${SITE_REPO_DIR:-$HOME/forever-bis-site}
[ -d "$SITE/.git" ] || { echo "no site repo at $SITE: git clone it there first" >&2; exit 1; }
if [ -z "${NO_PUBLISH:-}" ]; then      # start from what's published: a run that was stopped half-way leaves a part-done build behind
  git -C "$SITE" checkout -q -- public
  git -C "$SITE" clean -fdq public
  git -C "$SITE" pull -q --ff-only
fi

export SITE_DIR="$SITE/public"
run=(nice -n 19)
if [ -n "${CORES:-}" ]; then
  run+=(taskset -c "$CORES")
  n=$(taskset -c "$CORES" nproc)
else
  n=$(nproc)
fi
export SIM_WORKERS=${SIM_WORKERS:-$n}
[ -z "${QUICK:-}" ] || export SIM_FULL=3000

if [ -n "${1:-}" ]; then
  builds=$1
else                                       # the same list the nightly job would make
  builds=$("${run[@]}" python3 -m guide.run --plan "" --judge | sed -n 's/^builds=//p' | python3 -c 'import json,sys; print(",".join(json.load(sys.stdin)))')
fi
if [ -z "${1:-}" ] && [ -z "${NO_PUBLISH:-}" ]; then      # builds a new WoWSims version doesn't change were marked as checked
  git -C "$SITE" add public
  if ! git -C "$SITE" diff --cached --quiet; then
    git -C "$SITE" -c user.name="vanities" -c user.email="9370260+vanities@users.noreply.github.com" commit -q -m "Checked against the latest WoWSims: no re-sim needed for some builds"
    git -C "$SITE" push -q origin HEAD:main
    [ -n "$builds" ] || (cd "$SITE" && npx vercel deploy --prod --yes > /dev/null)
  fi
fi
[ -n "$builds" ] || { echo "every build is up to date"; exit 0; }
echo "simming: $builds  (${SIM_WORKERS} at a time${QUICK:+, quick})"
publish() {       # one build's pages: commit, push, deploy. Each build goes out as it finishes.
  [ -z "${NO_PUBLISH:-}" ] || return 0
  git -C "$SITE" add public
  if git -C "$SITE" diff --cached --quiet; then echo "$1: nothing changed"; return 0; fi
  git -C "$SITE" -c user.name="vanities" -c user.email="9370260+vanities@users.noreply.github.com" commit -q -m "Re-sim $1 (local)"
  git -C "$SITE" pull -q --rebase
  git -C "$SITE" push -q origin HEAD:main
  (cd "$SITE" && npx vercel deploy --prod --yes > /dev/null) && echo "$1: published and deployed"
}
for b in ${builds//,/ }; do
  args=(--spec "$b" --force)
  [ -z "${2:-}" ] || args=(--spec "$b" --only "$2")
  "${run[@]}" python3 -m guide.run "${args[@]}"
  publish "$b"
done
[ -z "${NO_PUBLISH:-}" ] || echo "pages written to $SITE_DIR (not published)"
