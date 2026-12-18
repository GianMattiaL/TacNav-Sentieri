# TacNav-Sentieri

Sentieri d'Europa per TacNav (dati OpenStreetMap): numero del sentiero e difficoltà su ogni sentiero.

- **Dati:** OpenStreetMap: il planet settimanale di OSM, tagliato con `dati/europa.poly` (poligono di openstreetmap.fr). Se il planet non è disponibile, l'estratto dell'Europa di Geofabrik o di openstreetmap.fr.
- **File:** `sentieri.pmtiles` nell'ultima release, zoom 12-14. GitHub lo rifà ogni lunedì.
- **Licenza dei dati:** © OpenStreetMap contributors, [ODbL](https://opendatacommons.org/licenses/odbl/).

## Contenuto del file

- Livello `sentieri`: vie `highway=path` e `via_ferrata` con `class`, `sac_scale`, `cai_scale`, `bicycle` (solo `designated`) e `brunnel`.
- Livello `percorsi`: vie dei percorsi escursionistici (`route=hiking` e `foot`) con `route_N_network`, `route_N_ref` e `route_N_name`, come `transportation_name` di OpenMapTiles.

## Come si fa

1. `scripts/fai_sentieri.sh` scarica il planet (circa 96 GB) e controlla l'MD5.
2. Lo script tiene solo sentieri e percorsi (osmium), cancella il planet e taglia l'Europa.
3. Planetiler fa il file con il profilo `profilo/Sentieri.java` (Java 25).

Il lavoro è in `.github/workflows/sentieri.yml`. Per avviarlo a mano: Actions → Sentieri Europa → Run workflow.
`ultimo.json` dice data, dimensione e fonte dell'ultimo file.

Sul proprio computer (Java 25, osmium, circa 110 GB liberi): `PLANETILER=planetiler.jar scripts/fai_sentieri.sh`.
