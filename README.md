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

## Carte regionali offline

Carte complete da scaricare sul telefono: la carta OpenMapTiles (strade, edifici, nomi, punti) con i livelli `sentieri` e `percorsi` dentro le stesse tile. Zoom 0-14.

- **Regioni:** `dati/carte.json`. Ogni file deve stare sotto i 2 GiB. Una regione troppo grande può avere delle parti (fasce di latitudine): un file per parte. L'Italia è un file solo (circa 1,9 GB).
- **Dati:** estratti per paese di openstreetmap.fr.
- **Rilievo:** per ogni regione anche `<id>-rilievo.pmtiles`, il modello del terreno di [Mapterhorn](https://mapterhorn.com/attribution) (tile Terrarium in WebP da 512 pixel, zoom 0-12, pixel di circa 14 m) dentro il poligono della regione. `scripts/fai_rilievo.py` legge dall'archivio planet di Mapterhorn solo le directory e le tile che servono (Italia: 0,82 GB in meno di un minuto).
- **File:** release `carte-AAAAMMGG-HHMM` (mai "latest"), un file `.pmtiles` per regione o parte e uno per il rilievo. GitHub le rifà il 3 di ogni mese.
- **Indice:** `carte.json` (nella release e qui): per ogni carta id, nomi, indirizzo, byte, SHA-256, data dei dati e confini. Le carte sono in `carte`, i rilievi in `rilievi` (tipo `rilievo`): le versioni dell'app fino alla 0.37.4 leggono solo `carte`.

Come si fa (`scripts/fai_carta.sh`, una regione per lavoro):

1. Lo script scarica l'estratto e controlla l'MD5.
2. Planetiler fa la carta con il profilo OpenMapTiles.
3. Planetiler fa i sentieri con `profilo/Sentieri.java`.
4. `scripts/unisci.py` mette insieme le tile dei due file e, se serve, divide la regione in parti.
5. `scripts/fai_rilievo.py` fa il rilievo della regione (passo a parte: se non riesce, la carta esce lo stesso).

Il lavoro è in `.github/workflows/carte.yml`. Per avviarlo a mano: Actions → Carte regionali → Run workflow (si possono scegliere le regioni).
