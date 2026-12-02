#!/usr/bin/env bash
# Watchdog for one running campaign: prints one line per event, checks every 60 s.
#   scripts/watch_campaign.sh <profile> <run-id>
# Events: non-pass outcomes (with a classification for MCM violations), no new result for
# 45 min, campaign container gone without end marker, orphaned simulator containers
# (> 12 min; Hartbreaker's sim timeout is 10 min), low RAM / disk, campaign finished.
PROFILE=$1; RUN=$2
[ -n "$RUN" ] || { echo "usage: $0 <profile> <run-id>"; exit 1; }
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG=$P/run-data/campaigns/$PROFILE/$RUN.jsonl
declare -A orph
seen=$( [ -f "$LOG" ] && wc -l < "$LOG" || echo 0 ); warned=""; idle=0; lowmem=0
ended=$(grep -c '"end"' "$LOG" 2>/dev/null)
while true; do
  if [ -f "$LOG" ]; then
    n=$(wc -l < "$LOG")
    if [ "$n" -gt "$seen" ]; then
      new=$(tail -n +$((seen+1)) "$LOG")
      echo "$new" | grep -v '"outcome": "pass"' | grep '"outcome"' | sed "s|^|RESULT $RUN: |"
      if echo "$new" | grep -q '"outcome": "mcm_violation"'; then
        python3 "$P/analysis/classify_run.py" "$P/run-data/campaigns/$PROFILE" "$RUN" 2>&1 \
          | grep -vE "^\s+[0-9]+\s+pass\b|^\s*seed|^$" | tail -4 | sed "s/^/CLASSIFY $RUN: /"
      fi
      seen=$n
    fi
    age=$(( $(date +%s) - $(stat -c %Y "$LOG") ))
    if ! grep -q '"end"' "$LOG" && [ $age -gt 2700 ] && [ "$warned" != "$n" ]; then
      echo "ISSUE $RUN: no new result for $((age/60)) min (hang?)"; warned=$n
    fi
    e=$(grep -c '"end"' "$LOG"); [ "$e" != "$ended" ] && { echo "EVENT $RUN finished"; ended=$e; exit 0; }
  fi
  if docker ps --format '{{.Image}}' | grep -q '^run:v1$'; then idle=0; else idle=$((idle+1)); fi
  [ $idle -eq 3 ] && echo "ISSUE $RUN: no run:v1 container for 3 min (campaign stopped or crashed?)"
  for c in $(docker ps --filter ancestor=naxriscv:v1 --format "{{.ID}}_{{.RunningFor}}" | tr " " "_" \
             | grep -E "(1[2-9]|[2-5][0-9])_minutes|hour" | cut -d_ -f1); do
    [ -z "${orph[$c]}" ] && { echo "ISSUE orphan simulator container: $c (docker rm -f $c)"; orph[$c]=1; }
  done
  ma=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
  if [ "$ma" -lt 400 ]; then lowmem=$((lowmem+1)); else lowmem=0; fi
  [ $lowmem -eq 5 ] && echo "ISSUE RAM available only ${ma} MB for 5 min (reduce --workers)"
  df=$(df -BG --output=avail "$P" | tail -1 | tr -dc 0-9); [ "$df" -lt 10 ] && echo "ISSUE disk low: ${df}G"
  sleep 60
done
