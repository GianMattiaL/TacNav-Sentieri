#!/usr/bin/env bash
# Fa la carta completa offline di una regione (dati/carte.json): carta OpenMapTiles fatta con Planetiler
# (come quella di OpenFreeMap) e sentieri con la difficoltà e i numeri dei percorsi (profilo/Sentieri.java),
# uniti in un PMTiles (scripts/unisci.py). Se la regione ha delle parti, un file per parte.
# Variabili: REGIONE (id), PLANETILER (jar), JAVA (java 25), MEMORIA (es. 10g), LAVORO (cartella di lavoro),
# DATI_BASE (acqua, laghi, Natural Earth già scaricati), USCITA (cartella dei file finali),
# URL_BASE (indirizzo della release, con la "/" finale), PYTHON.
set -euo pipefail
JAVA="${JAVA:-java}"
PLANETILER="${PLANETILER:-planetiler.jar}"
MEMORIA="${MEMORIA:-10g}"
LAVORO="${LAVORO:-lavoro}"
DATI_BASE="${DATI_BASE:-dati-base}"
USCITA="${USCITA:-uscita}"
PYTHON="${PYTHON:-python3}"
QUI="$(cd "$(dirname "$0")/.." && pwd)"
AGENTE="TacNav-Sentieri (carte regionali)"
SERVER="https://download.openstreetmap.fr/extracts"

conf="$(jq -c --arg id "$REGIONE" '.[] | select(.id == $id)' "$QUI/dati/carte.json")"
[ -n "$conf" ] || { echo "Regione sconosciuta: $REGIONE"; exit 1; }
fonte="$(jq -r .fonte <<< "$conf")"
mkdir -p "$LAVORO/tmp" "$USCITA"
pbf="$LAVORO/$REGIONE.osm.pbf"
url="$SERVER/$fonte.osm.pbf"

echo "== Scarico $url ($(date -u +%H:%M))"
md5="$(curl -sfL --retry 3 -A "$AGENTE" "$url.md5" | cut -d' ' -f1)"
[ ${#md5} = 32 ] || { echo "MD5 non disponibile"; exit 1; }
for prova in 1 2 3 4 5; do
  rc=0
  curl -fL --connect-timeout 30 --speed-limit 1000000 --speed-time 300 -C - -A "$AGENTE" -sS -o "$pbf" "$url" || rc=$?
  [ "$rc" = 0 ] && break
  echo "Download interrotto (codice $rc, tentativo $prova)"
  [ "$prova" = 5 ] && exit 1
  sleep $((prova * 30))
done
echo "$md5  $pbf" | md5sum -c --quiet -
# Data dei dati: quella del file sul server.
data="$(date -u -d "$(curl -sfIL -A "$AGENTE" "$url" | tr -d '\r' | awk 'tolower($1)=="last-modified:" {$1=""; d=$0} END {print d}')" +%Y-%m-%d)"
ls -la "$pbf"
echo "Dati del $data"

echo "== Carta OpenMapTiles ($(date -u +%H:%M))"
"$JAVA" "-Xmx$MEMORIA" -jar "$PLANETILER" --osm-path="$pbf" --output="$LAVORO/carta.pmtiles" \
  --download-dir="$DATI_BASE" --tmpdir="$LAVORO/tmp" --maxzoom=14 --force
ls -la "$LAVORO/carta.pmtiles"

echo "== Sentieri ($(date -u +%H:%M))"
osmium tags-filter "$pbf" w/highway=path,via_ferrata r/route=hiking,foot \
  -o "$LAVORO/sentieri.osm.pbf" --overwrite --no-progress
rm -f "$pbf"
"$JAVA" "-Xmx$MEMORIA" -cp "$PLANETILER" "$QUI/profilo/Sentieri.java" \
  --osm="$LAVORO/sentieri.osm.pbf" --out="$LAVORO/sentieri.pmtiles" --minzoom=12 --maxzoom=14 --tmpdir="$LAVORO/tmp" --force
ls -la "$LAVORO/sentieri.pmtiles"

echo "== Unione ($(date -u +%H:%M))"
"$PYTHON" "$QUI/scripts/unisci.py" "$LAVORO/carta.pmtiles" "$LAVORO/sentieri.pmtiles" "$conf" "$USCITA" "$data" "$URL_BASE"
rm -f "$LAVORO/carta.pmtiles" "$LAVORO/sentieri.pmtiles" "$LAVORO/sentieri.osm.pbf"
# GitHub accetta file di release fino a 2 GiB.
for f in "$USCITA"/*.pmtiles; do
  [ "$(stat -c %s "$f")" -lt 2147483648 ] || { echo "$f è troppo grande per una release: dividere la regione in parti"; exit 1; }
done
echo "== Fine ($(date -u +%H:%M))"
