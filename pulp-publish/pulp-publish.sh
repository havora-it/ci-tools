#!/usr/bin/env bash
# pulp-publish.sh <testing|release> <verzeichnis>
# Lädt alle .deb/.rpm aus <verzeichnis> in den Kanal – nur diese Pakete.
set -euo pipefail
CH=${1:?Kanal fehlt}; DIR=${2:?Verzeichnis fehlt}
[[ $CH == testing || $CH == release ]] || { echo "Kanal muss testing oder release sein"; exit 1; }
: "${PULP_URL:?}" "${PULP_USER:?}" "${PULP_PASSWORD:?}"
DEB_DISTS="${DEB_DISTS-bookworm trixie}"
RPM_TARGETS="${RPM_TARGETS-el9 el10 fedora suse}"
# anderes deb-Repository (z. B. havora-testing), Vorgabe deb-<Kanal>
DEB_REPO="${PULP_DEB_REPOSITORY:-deb-$CH}"
API="$PULP_URL/pulp/api/v3"

c() { curl -fsS -u "$PULP_USER:$PULP_PASSWORD" "$@"; }
wait_task() {
  local s
  while :; do
    s=$(c "$PULP_URL$1" | jq -r .state)
    case $s in
      completed) return 0 ;;
      failed|canceled) c "$PULP_URL$1" | jq .error; exit 1 ;;
    esac
    sleep 1
  done
}
repo() { c "$API/repositories/$1/?name=$2" | jq -re '.results[0].pulp_href'; }

shopt -s nullglob
debs=("$DIR"/*.deb); rpms=("$DIR"/*.rpm)
(( ${#debs[@]} + ${#rpms[@]} )) || { echo "keine Pakete in $DIR"; exit 1; }

# --- deb -------------------------------------------------------------------
if (( ${#debs[@]} )) && [[ -n $DEB_DISTS ]]; then
  R=$(repo deb/apt "$DEB_REPO") || { echo "deb-Repository $DEB_REPO nicht gefunden oder nicht lesbar"; exit 1; }
  for f in "${debs[@]}"; do
    for d in $DEB_DISTS; do
      echo "deb  $DEB_REPO/$d  ← $(basename "$f")"
      t=$(c -F file=@"$f" -F repository="$R" -F distribution="$d" -F component=main \
            "$API/content/deb/packages/" | jq -r .task) \
        || { echo "Upload nach $DEB_REPO fehlgeschlagen (bei 403 fehlt PULP_USER die Rolle deb.aptrepository_owner auf dem Repository)"; exit 1; }
      wait_task "$t"
    done
  done
  # signing-services ist in Pulp nur für Admins lesbar → href per Secret bevorzugen
  SIGN="${PULP_SIGNING_SERVICE:-}"
  if [[ -z $SIGN ]]; then
    SIGN=$(c "$API/signing-services/?name=bashclub-apt" | jq -re '.results[0].pulp_href') \
      || { echo "Signing-Service nicht lesbar – PULP_SIGNING_SERVICE setzen"; exit 1; }
  fi
  t=$(c -H 'Content-Type: application/json' "$API/publications/deb/apt/" \
        -d "{\"repository\":\"$R\",\"structured\":true,\"simple\":false,\"signing_service\":\"$SIGN\"}" | jq -r .task)
  wait_task "$t"
  echo "deb  $DEB_REPO veröffentlicht"
fi

# --- rpm -------------------------------------------------------------------
if (( ${#rpms[@]} )) && [[ -n $RPM_TARGETS ]]; then
  for tg in $RPM_TARGETS; do
    R=$(repo rpm/rpm "rpm-$CH-$tg") || { echo "rpm-Repository rpm-$CH-$tg nicht gefunden oder nicht lesbar"; exit 1; }
    for f in "${rpms[@]}"; do
      # Dateien mit .el9./.el10./.fedora./.suse. im Namen nur ins passende Ziel
      if [[ $(basename "$f") =~ \.(el9|el10|fedora|suse)\. ]] && [[ ${BASH_REMATCH[1]} != "$tg" ]]; then continue; fi
      echo "rpm  $CH/$tg  ← $(basename "$f")"
      # /content/rpm/packages/ (nicht .../upload/): legt das Paket per Task im
      # Repository an (neue Version -> autopublish) und prueft die Repo-Rechte.
      # .../upload/ ist synchron, nimmt kein Repository und braucht die globale
      # Berechtigung rpm.upload_rpm_packages.
      t=$(c -F file=@"$f" -F repository="$R" "$API/content/rpm/packages/" | jq -r .task) \
        || { echo "Upload nach rpm-$CH-$tg fehlgeschlagen (bei 403 fehlt PULP_USER die Rolle rpm.rpmrepository_owner auf dem Repository)"; exit 1; }
      wait_task "$t"
    done
  done
  echo "rpm  $CH veröffentlicht (autopublish)"
fi
echo "fertig: $CH"