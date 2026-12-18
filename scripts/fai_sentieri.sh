#!/usr/bin/env bash
# Fa il file dei sentieri (PMTiles) dagli estratti OSM elencati in $1 (un URL per riga).
# Un paese alla volta: scarica, tiene solo sentieri e percorsi escursionistici, cancella il paese.
# Poi unisce i pezzi, toglie i doppioni sui confini e fa il file con Planetiler.
# Variabili: PLANETILER (jar), JAVA (programma java 25), USCITA (file finale), MEMORIA (es. 12g).
set -euo pipefail
ELENCO="$1"
JAVA="${JAVA:-java}"
PLANETILER="${PLANETILER:-planetiler.jar}"
USCITA="${USCITA:-sentieri.pmtiles}"
MEMORIA="${MEMORIA:-12g}"
QUI="$(cd "$(dirname "$0")/.." && pwd)"
LAVORO="${LAVORO:-lavoro}"
mkdir -p "$LAVORO/pezzi" "$LAVORO/tmp"

n=0
while read -r url; do
  [ -z "$url" ] && continue
  n=$((n + 1))
  nome="$(basename "$url" .osm.pbf)"
  pezzo="$LAVORO/pezzi/$nome.osm.pbf"
  [ -s "$pezzo" ] && continue
  echo "== $n $nome"
  for prova in 1 2 3 4; do
    if curl -sfL --retry 3 -o "$LAVORO/paese.osm.pbf" "$url"; then break; fi
    [ "$prova" = 4 ] && { echo "Download fallito: $url"; exit 1; }
    sleep $((prova * 30))
  done
  osmium tags-filter "$LAVORO/paese.osm.pbf" w/highway=path,via_ferrata r/route=hiking,foot \
    -o "$pezzo" --overwrite --no-progress
  rm -f "$LAVORO/paese.osm.pbf"
  ls -la "$pezzo"
done < "$ELENCO"

echo "== Unione"
osmium merge "$LAVORO"/pezzi/*.osm.pbf -o "$LAVORO/unito.osm.pbf" --overwrite --no-progress
rm -rf "$LAVORO/pezzi"
python3 "$QUI/scripts/doppioni.py" "$LAVORO/unito.osm.pbf" "$LAVORO/europa.osm.pbf"
rm -f "$LAVORO/unito.osm.pbf"
ls -la "$LAVORO/europa.osm.pbf"

echo "== Planetiler"
"$JAVA" "-Xmx$MEMORIA" -cp "$PLANETILER" "$QUI/profilo/Sentieri.java" \
  --osm="$LAVORO/europa.osm.pbf" --out="$USCITA" --minzoom=12 --maxzoom=14 --tmpdir="$LAVORO/tmp"
rm -rf "$LAVORO"
ls -la "$USCITA"
