#!/usr/bin/env bash
# Fa il file dei sentieri d'Europa (PMTiles) da un unico estratto OSM dell'Europa.
# Prova le fonti in ordine: scarica il file, controlla l'MD5, tiene solo sentieri e percorsi
# escursionistici (osmium), cancella l'estratto e fa il file con Planetiler.
# Variabili: PLANETILER (jar), JAVA (programma java 25), USCITA (file finale), MEMORIA (es. 12g),
# LAVORO (cartella di lavoro), FONTI (righe "URL-del-file URL-dell-md5").
set -euo pipefail
JAVA="${JAVA:-java}"
PLANETILER="${PLANETILER:-planetiler.jar}"
USCITA="${USCITA:-sentieri.pmtiles}"
MEMORIA="${MEMORIA:-12g}"
LAVORO="${LAVORO:-lavoro}"
QUI="$(cd "$(dirname "$0")/.." && pwd)"
# Geofabrik rifiuta a volte i server di GitHub: allora si usa openstreetmap.fr.
FONTI="${FONTI:-https://download.geofabrik.de/europe-latest.osm.pbf https://download.geofabrik.de/europe-latest.osm.pbf.md5
https://download.openstreetmap.fr/extracts/europe.osm.pbf https://download.openstreetmap.fr/extracts/europe.osm.pbf.md5}"
AGENTE="TacNav-Sentieri (lavoro settimanale)"
mkdir -p "$LAVORO/tmp"
ESTRATTO="$LAVORO/europa-completa.osm.pbf"

scarica() { # $1 = URL del file, $2 = URL dell'MD5
  local md5
  md5="$(curl -sfL --retry 3 -A "$AGENTE" "$2" | cut -d' ' -f1)" || return 1
  [ ${#md5} = 32 ] || return 1
  rm -f "$ESTRATTO"
  for prova in 1 2 3 4 5; do
    # -C - continua da dove si è fermato il tentativo prima.
    if curl -fL --retry 3 --retry-all-errors -C - -A "$AGENTE" -sS -o "$ESTRATTO" "$1"; then break; fi
    [ "$prova" = 5 ] && return 1
    sleep $((prova * 30))
  done
  echo "$md5  $ESTRATTO" | md5sum -c --quiet -
}

ok=""
while read -r file md5; do
  [ -z "$file" ] && continue
  echo "== Scarico $file"
  if scarica "$file" "$md5"; then ok="$file"; break; fi
  echo "Fonte non disponibile: $file"
  rm -f "$ESTRATTO"
done <<< "$FONTI"
[ -n "$ok" ] || { echo "Nessuna fonte disponibile"; exit 1; }
ls -la "$ESTRATTO"
echo "$ok" > "$LAVORO/fonte.txt"

echo "== Filtro"
osmium tags-filter "$ESTRATTO" w/highway=path,via_ferrata r/route=hiking,foot \
  -o "$LAVORO/europa.osm.pbf" --overwrite --no-progress
rm -f "$ESTRATTO"
ls -la "$LAVORO/europa.osm.pbf"

echo "== Planetiler"
"$JAVA" "-Xmx$MEMORIA" -cp "$PLANETILER" "$QUI/profilo/Sentieri.java" \
  --osm="$LAVORO/europa.osm.pbf" --out="$USCITA" --minzoom=12 --maxzoom=14 --tmpdir="$LAVORO/tmp"
ls -la "$USCITA"
