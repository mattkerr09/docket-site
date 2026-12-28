# Sourced by scripts/deploy.sh. No update file names a new version until a buyer's whole job was done on that exact file.
#
# An installed copy offers whatever these files name, so they are read out of the commit that is about to be published,
# not out of the working folder. ~/ops/bin/feed-gate.py decides; it passes in seconds when no version changes, and
# going back to an older version always works. There is no switch to skip it: a missing file or a missing gate stops too.
buyer_job_guard() {
  local from="$1" name folder
  folder="$(mktemp -d)" || return 1
  for name in updater.json updater-darwin.json updater-windows.json; do
    git show "$from$name" > "$folder/$name" || { echo "FAIL  $from$name can't be read" >&2; return 1; }
  done
  /Library/Developer/CommandLineTools/usr/bin/python3 "$HOME/ops/bin/feed-gate.py" passed check-engine \
    --feed "$folder/updater.json" --feed "$folder/updater-darwin.json" --feed "$folder/updater-windows.json" || {
    echo "FAIL  an update file names a version no buyer's whole job was done on. The update files stay as they are." >&2
    return 1
  }
}
