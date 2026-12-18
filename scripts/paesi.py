"""Elenco degli estratti OSM dei paesi d'Europa da Geofabrik (un URL per riga), dal più piccolo al più
grande. Senza i gruppi che si sovrappongono ai paesi (Alpi, DACH, Gran Bretagna e Irlanda)."""
import json, sys, urllib.request

GRUPPI = {"alps", "dach", "britain-and-ireland"}
INDICE = "https://download.geofabrik.de/index-v1-nogeom.json"

req = urllib.request.Request(INDICE, headers={"User-Agent": "TacNav-Sentieri"})
data = json.load(urllib.request.urlopen(req, timeout=60))
urls = []
for f in data["features"]:
    p = f["properties"]
    if p.get("parent") == "europe" and p["id"] not in GRUPPI and "pbf" in p.get("urls", {}):
        urls.append(p["urls"]["pbf"])
if len(urls) < 40:
    sys.exit(f"Elenco dei paesi troppo corto ({len(urls)}): indice Geofabrik cambiato?")
print("\n".join(sorted(urls)))
