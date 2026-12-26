#!/bin/bash
# ─────────────────────────────────────────────────────────────────────────────
# Deploy Pickz Beta: the test copy of the page at https://pickz.fadesports.app/pickz-beta.html (and /beta).
# Run from the Mac. Code comes from the beta worktree (~/nba-engine-beta, branch pickz-beta) and goes to its own
# folder on the VM (~/nba-engine-beta), never to ~/nba-engine: the live page, its data jobs and its worker are not
# touched. The beta page reads the live data files, so a page-only idea needs nothing more than this.
#     ./pickz_beta_deploy.sh                       # from ~/nba-engine-beta
#     BETA_SRC=~/somewhere ./pickz_beta_deploy.sh
# An idea you like moves to live by merging its commit into q15-live and deploying as usual (nba_vm_deploy.sh).
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail
VM=ubuntu@155.248.217.149
KEY="$HOME/.ssh/oracle_vm"
SRC="${BETA_SRC:-$HOME/nba-engine-beta}"; SRC="${SRC%/}/"
DOCS=/home/ubuntu/tennis-odds-collector/docs
HEAD_C=$(git -C "$SRC" rev-parse HEAD)
if [ "${FORCE:-0}" != 1 ] && [ -n "$(git -C "$SRC" status --porcelain -- '*.py')" ]; then
  echo "REFUSED: uncommitted code changes in $SRC; commit first (or FORCE=1)"; exit 1
fi
ssh -i "$KEY" -o ConnectTimeout=20 "$VM" 'mkdir -p nba-engine-beta'
rsync -a --delete --itemize-changes -e "ssh -i $KEY -o ConnectTimeout=20" \
  --include='*.py' --exclude='*' "$SRC" "$VM:nba-engine-beta/" | grep -v '^\.' || true
ssh -i "$KEY" -o ConnectTimeout=20 "$VM" "cd nba-engine-beta && python3 pickz_beta.py --out $DOCS && echo $HEAD_C > .deployed_commit"
# the NFL team defense tables (docs/nflvs): built from the live stores, read-only, until the live build writes them itself
ssh -i "$KEY" -o ConnectTimeout=20 "$VM" "[ -f nba-engine/nfl_vs.py ] || (cd nba-engine-beta && NFL_STATS_DB=\$HOME/nba-engine/nfl_stats.sqlite NFL_CLOSE_BOARDS=\$HOME/nba-engine/nfl_close_boards.json nice python3 nfl_vs.py --out $DOCS)"
# the NBA pace ranks for the Pace filter (docs/nba_pace.json), read-only, until the live payload carries them itself
ssh -i "$KEY" -o ConnectTimeout=20 "$VM" "grep -q 'def pace_ranks' nba-engine/nba_research.py || (cd nba-engine-beta && nice python3 nba_pace.py --db \$HOME/nba-engine/nba_matchup.sqlite --out $DOCS)"
echo "beta deployed ${HEAD_C:0:10} -> https://pickz.fadesports.app/pickz-beta.html"
