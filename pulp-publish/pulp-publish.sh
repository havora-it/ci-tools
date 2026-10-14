#!/usr/bin/env bash
# pulp-publish.sh <testing|release> <verzeichnis-mit-paketen>
# Lädt alle .deb/.rpm aus dem Verzeichnis in den Kanal. Nur diese Pakete, sonst nichts.
set -euo pipefail
CH=$1; DIR=$2
: "${PULP_URL:?}" "${PULP_USER:?}" "${PULP_PASSWORD:?}"
DEB_DISTS="${DEB_DISTS:-bookworm trixie}"
RPM_TARGETS="${RPM_TARGETS:-el9 el10 fedora suse}"
API="$PULP_URL/pulp/api/v3"
c() { curl -fsS -u "$PULP_USER:$PULP_PASSWORD" "$@"; }
wait_task() {
  local s; while :; do
    s=$(c "$PULP_URL$1" | jq -r .state)
    case $s in completed) return 0;; failed|canceled) c "$PULP_URL$1" | jq .error; return 1;; esac
    sleep 1; done; }
repo() { c "$API/repositories/$1/?name=$2" | jq -re '.results[0].pulp_href'; }
shopt -s nullglob
debs=("$DIR"/*.deb); rpms=("$DIR"/*.rpm)

if ((${#debs[@]})); then
  R=$(repo deb/apt "deb-$CH")
  for f in "${debs[@]}"; do for d in $DEB_DISTS; do
    echo "deb  $CH/$d ← $(basename "$f")"
    t=$(c -F file=@"$f" -F repository="$R" -F distribution="$d" -F component=main \
          "$API/content/deb/packages/" | jq -r .task)
    wait_task "$t"
  done; done
  SIGN=$(c "$API/signing-services/?name=bashclub-apt" | jq -r '.results[0].pulp_href')
  t=$(c -H 'Content-Type: application/json' "$API/publications/deb/apt/" \
        -d "{\"repository\":\"$R\",\"structured\":true,\"simple\":false,\"signing_service\":\"$SIGN\"}" | jq -r .task)
  wait_task "$t"
fi

if ((${#rpms[@]})); then
  for tg in $RPM_TARGETS; do
    R=$(repo rpm/rpm "rpm-$CH-$tg")
    for f in "${rpms[@]}"; do
      # Dateien mit .el9./.el10./.fedora./.suse. im Namen nur ins passende Ziel, alle anderen überall hin
      if [[ $(basename "$f") =~ \.(el9|el10|fedora|suse)\. ]] && [[ ${BASH_REMATCH[1]} != "$tg" ]]; then continue; fi
      echo "rpm  $CH/$tg ← $(basename "$f")"
      t=$(c -F file=@"$f" -F repository="$R" "$API/content/rpm/packages/upload/" | jq -r .task)
      wait_task "$t"
    done
  done   # rpm-Repos veröffentlichen per autopublish selbst
fi
echo "fertig: $CH"