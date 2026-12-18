#!/usr/bin/env bash
# Fa il file dei sentieri d'Europa (PMTiles) da un estratto OSM.
# Prova le fonti in ordine: scarica il file, controlla l'MD5, tiene solo sentieri e percorsi
# escursionistici (osmium), cancella il file scaricato e fa il file con Planetiler.
# Variabili: PLANETILER (jar), JAVA (programma java 25), USCITA (file finale), MEMORIA (es. 12g),
# LAVORO (cartella di lavoro), FONTI (righe "tipo URL": tipo "europa" o "pianeta").
set -euo pipefail
JAVA="${JAVA:-java}"
PLANETILER="${PLANETILER:-planetiler.jar}"
USCITA="${USCITA:-sentieri.pmtiles}"
MEMORIA="${MEMORIA:-12g}"
LAVORO="${LAVORO:-lavoro}"
QUI="$(cd "$(dirname "$0")/.." && pwd)"
# 1. Planet di OpenStreetMap (circa 96 GB, sui server Amazon di OSM, veloce): si taglia l'Europa con dati/europa.poly.
# 2. Geofabrik (solo Europa): rifiuta a volte i server di GitHub o li fa andare piano.
# 3. openstreetmap.fr (solo Europa): circa 10 MB/s, aggiornato ogni 2 settimane circa.
# Se una fonte va sotto 5 MB/s per 5 minuti, si passa alla fonte dopo.
FONTI="${FONTI:-pianeta https://planet.openstreetmap.org/pbf/planet-latest.osm.pbf
europa https://download.geofabrik.de/europe-latest.osm.pbf
europa https://download.openstreetmap.fr/extracts/europe.osm.pbf}"
AGENTE="TacNav-Sentieri (lavoro settimanale)"
BREVE=(-sfL --retry 3 --connect-timeout 30 --max-time 120 -A "$AGENTE")
mkdir -p "$LAVORO/tmp"
ESTRATTO="$LAVORO/estratto.osm.pbf"

scarica() { # $1 = URL; l'MD5 è nello stesso posto, con ".md5" in fondo
  local vero md5 byte libero rc
  # "latest" porta al file con la data: si prende quell'indirizzo, poi il suo MD5.
  vero="$(curl "${BREVE[@]}" -I -o /dev/null -w '%{url_effective}' "$1")" || return 1
  byte="$(curl "${BREVE[@]}" -I "$vero" | tr -d '\r' | awk 'tolower($1)=="content-length:" {n=$2} END {print n+0}')"
  libero="$(df -B1 --output=avail "$LAVORO" | tail -1)"
  if [ "$byte" -gt 0 ] && [ $((byte + 12000000000)) -gt "$libero" ]; then
    echo "Disco insufficiente: servono $byte byte + 12 GB, liberi $libero"; return 1
  fi
  md5="$(curl "${BREVE[@]}" "$vero.md5" | cut -d' ' -f1)" || return 1
  [ ${#md5} = 32 ] || return 1
  echo "File: $vero ($byte byte)"
  rm -f "$ESTRATTO"
  for prova in 1 2 3 4 5; do
    # -C - continua da dove si è fermato il tentativo prima. Codice 28 = troppo lento.
    rc=0
    curl -fL --connect-timeout 30 --speed-limit 5000000 --speed-time 300 -C - -A "$AGENTE" -sS \
      -o "$ESTRATTO" "$vero" || rc=$?
    [ "$rc" = 0 ] && break
    echo "Download interrotto (codice $rc, tentativo $prova, $(date -u +%H:%M))"
    [ "$rc" = 28 ] && return 1
    [ "$prova" = 5 ] && return 1
    sleep $((prova * 30))
  done
  echo "Scaricato ($(date -u +%H:%M)), controllo l'MD5"
  echo "$md5  $ESTRATTO" | md5sum -c --quiet - && echo "$vero" > "$LAVORO/fonte.txt"
}

tipo=""
while read -r t url; do
  [ -z "$url" ] && continue
  echo "== Scarico $url ($(date -u +%H:%M))"
  if scarica "$url"; then tipo="$t"; break; fi
  echo "Fonte non disponibile: $url"
  rm -f "$ESTRATTO"
done <<< "$FONTI"
[ -n "$tipo" ] || { echo "Nessuna fonte disponibile"; exit 1; }
ls -la "$ESTRATTO"

echo "== Filtro ($(date -u +%H:%M))"
osmium tags-filter "$ESTRATTO" w/highway=path,via_ferrata r/route=hiking,foot \
  -o "$LAVORO/filtrato.osm.pbf" --overwrite --no-progress
rm -f "$ESTRATTO"
if [ "$tipo" = pianeta ]; then
  echo "== Taglio dell'Europa ($(date -u +%H:%M))"
  osmium extract -p "$QUI/dati/europa.poly" "$LAVORO/filtrato.osm.pbf" \
    -o "$LAVORO/europa.osm.pbf" --overwrite --no-progress
  rm -f "$LAVORO/filtrato.osm.pbf"
else
  mv "$LAVORO/filtrato.osm.pbf" "$LAVORO/europa.osm.pbf"
fi
ls -la "$LAVORO/europa.osm.pbf"

echo "== Planetiler ($(date -u +%H:%M))"
"$JAVA" "-Xmx$MEMORIA" -cp "$PLANETILER" "$QUI/profilo/Sentieri.java" \
  --osm="$LAVORO/europa.osm.pbf" --out="$USCITA" --minzoom=12 --maxzoom=14 --tmpdir="$LAVORO/tmp"
ls -la "$USCITA"
echo "== Fine ($(date -u +%H:%M))"
