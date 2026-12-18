# TacNav-Sentieri

Sentieri d'Europa per TacNav (dati OpenStreetMap): numero del sentiero e difficoltà su ogni sentiero.

- **Dati:** OpenStreetMap, estratti dei paesi d'Europa di Geofabrik.
- **File:** `sentieri.pmtiles` nell'ultima release, zoom 12-14. GitHub lo rifà ogni lunedì.
- **Licenza dei dati:** © OpenStreetMap contributors, [ODbL](https://opendatacommons.org/licenses/odbl/).

## Contenuto del file

- Livello `sentieri`: vie `highway=path` e `via_ferrata` con `class`, `sac_scale`, `cai_scale`, `bicycle` (solo `designated`) e `brunnel`.
- Livello `percorsi`: vie dei percorsi escursionistici (`route=hiking` e `foot`) con `route_N_network`, `route_N_ref` e `route_N_name`, come `transportation_name` di OpenMapTiles.

## Come si fa

1. `scripts/paesi.py` legge l'elenco dei paesi d'Europa da Geofabrik.
2. `scripts/fai_sentieri.sh` scarica un paese alla volta e tiene solo sentieri e percorsi (osmium).
3. Lo script unisce i pezzi e toglie i doppioni sui confini (`scripts/doppioni.py`).
4. Planetiler fa il file con il profilo `profilo/Sentieri.java` (Java 25).

Il lavoro è in `.github/workflows/sentieri.yml`. Per avviarlo a mano: Actions → Sentieri Europa → Run workflow.

Sul proprio computer (Java 25, osmium, Python con `osmium`): `python3 scripts/paesi.py > paesi.txt`, poi `PLANETILER=planetiler.jar scripts/fai_sentieri.sh paesi.txt`.
