#!/usr/bin/env python3
"""Rilievo di una regione per TacNav, da scaricare accanto alla carta regionale.

Prende dal modello del terreno di Mapterhorn (https://mapterhorn.com: tile Terrarium in WebP senza
perdita, 512 pixel) le tile che toccano il poligono della regione, dallo zoom 0 a ZOOM_MASSIMO, e le
mette in un solo PMTiles. L'archivio planet di Mapterhorn pesa centinaia di GB: lo script legge solo
le directory che servono e poi i dati delle tile a blocchi, con richieste HTTP Range in parallelo.
Scrive anche <id>.json per l'indice carte.json (tipo "rilievo").

Uso: fai_rilievo.py regione.json poligono.poly cartella_uscita data url_base [zoom_massimo]
"""
import hashlib
import json
import math
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from pmtiles.tile import Compression, TileType, deserialize_directory, deserialize_header, find_tile, zxy_to_tileid
from pmtiles.writer import Writer
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from shapely.prepared import prep

PLANET = "https://s3.us-west-2.amazonaws.com/us-west-2.opendata.source.coop/mapterhorn/mapterhorn/planet.pmtiles"

# Zoom 12 da 512 pixel: un pixel di circa 14 m in Italia (lo zoom 13 di Mapterhorn triplicherebbe il peso).
ZOOM_MASSIMO = 12

# Tile vicine nell'archivio si leggono con una sola richiesta, fino a questo buco e a questo blocco.
BUCO = 256 * 1024
BLOCCO = 16 * 1024 * 1024
FILI = 16
LIMITE_FILE = 2 * 1024 ** 3  # le release di GitHub accettano file sotto i 2 GiB


def leggi(url, inizio, lunghezza, prove=6):
    for prova in range(prove):
        try:
            req = urllib.request.Request(url, headers={"Range": f"bytes={inizio}-{inizio + lunghezza - 1}"})
            with urllib.request.urlopen(req, timeout=120) as r:
                b = r.read()
            if len(b) == lunghezza:
                return b
            raise IOError(f"letti {len(b)} byte invece di {lunghezza}")
        except Exception as e:
            if prova == prove - 1:
                raise
            print(f"Riprovo ({e})", flush=True)
            time.sleep(2 ** prova)


def poligono(percorso):
    """Poligono nel formato .poly di Osmosis (quello di openstreetmap.fr), buchi compresi."""
    pieni, buchi, punti, buco = [], [], None, False
    righe = open(percorso).read().splitlines()
    for riga in righe[1:]:  # la prima riga è il nome del poligono
        t = riga.strip()
        if not t:
            continue
        if t == "END":
            if punti is not None:
                (buchi if buco else pieni).append(Polygon(punti))
                punti = None
            continue
        if punti is None:
            punti, buco = [], t.startswith("!")
            continue
        x, y = t.split()[:2]
        punti.append((float(x), float(y)))
    p = unary_union([q.buffer(0) for q in pieni])
    if buchi:
        p = p.difference(unary_union([q.buffer(0) for q in buchi]))
    return p


def riquadro(z, x, y):
    def lon(v):
        return v / (1 << z) * 360 - 180

    def lat(v):
        return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * v / (1 << z)))))
    return box(lon(x), lat(y + 1), lon(x + 1), lat(y))


def tile_della_regione(area, zmax):
    p = prep(area)
    w, s, e, n = area.bounds
    for z in range(zmax + 1):
        k = 1 << z

        def tx(lon):
            return min(k - 1, max(0, int((lon + 180) / 360 * k)))

        def ty(lat):
            r = math.radians(max(-85.05, min(85.05, lat)))
            return min(k - 1, max(0, int((1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * k)))
        for x in range(tx(w), tx(e) + 1):
            for y in range(ty(n), ty(s) + 1):
                if p.intersects(riquadro(z, x, y)):
                    yield z, x, y


class Archivio:
    def __init__(self, url):
        self.url = url
        self.h = deserialize_header(leggi(url, 0, 127))
        self.cartelle = {}

    def cartella(self, inizio, lunghezza):
        k = (inizio, lunghezza)
        if k not in self.cartelle:
            self.cartelle[k] = deserialize_directory(leggi(self.url, inizio, lunghezza))
        return self.cartelle[k]

    def voce(self, tid):
        """(posizione, lunghezza) dei dati della tile, o None se l'archivio non la ha."""
        h = self.h
        inizio, lunghezza = h["root_offset"], h["root_length"]
        for _ in range(4):
            e = find_tile(self.cartella(inizio, lunghezza), tid)
            if e is None:
                return None
            if e.run_length > 0:
                return h["tile_data_offset"] + e.offset, e.length
            inizio, lunghezza = h["leaf_directory_offset"] + e.offset, e.length
        return None


def main():
    regione, poly, uscita, data, url_base = sys.argv[1:6]
    zmax = int(sys.argv[6]) if len(sys.argv) > 6 else ZOOM_MASSIMO
    conf = json.loads(regione)
    os.makedirs(uscita, exist_ok=True)
    area = poligono(poly)
    t0 = time.time()

    a = Archivio(PLANET)
    if a.h["tile_type"] != TileType.WEBP:
        sys.exit("Mapterhorn: le tile non sono WebP")
    voci = []
    for z, x, y in tile_della_regione(area, zmax):
        tid = zxy_to_tileid(z, x, y)
        v = a.voce(tid)
        if v is not None:
            voci.append((tid, v[0], v[1]))
    print(f"{len(voci):,} tile, {sum(v[2] for v in voci) / 1e9:.2f} GB, {len(a.cartelle)} directory lette "
          f"in {time.time() - t0:.0f} s", flush=True)

    # Blocchi di dati contigui nell'archivio.
    per_posizione = sorted(set((v[1], v[2]) for v in voci))
    blocchi = []
    for pos, lung in per_posizione:
        if blocchi and pos - blocchi[-1][1] <= BUCO and pos + lung - blocchi[-1][0] <= BLOCCO:
            blocchi[-1][1] = max(blocchi[-1][1], pos + lung)
        else:
            blocchi.append([pos, pos + lung])
    print(f"{len(blocchi):,} richieste", flush=True)

    dati = {}

    def scarica(b):
        buf = leggi(PLANET, b[0], b[1] - b[0])
        return b[0], buf

    letti = 0
    with ThreadPoolExecutor(FILI) as ex:
        for inizio, buf in ex.map(scarica, blocchi):
            dati[inizio] = buf
            letti += len(buf)
    print(f"Scaricati {letti / 1e9:.2f} GB in {time.time() - t0:.0f} s", flush=True)
    inizi = sorted(dati)

    def pezzo(pos, lung):
        # Blocco che contiene la tile: il più grande inizio non oltre pos.
        lo, hi = 0, len(inizi) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if inizi[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        b = inizi[lo]
        return dati[b][pos - b:pos - b + lung]

    rid = conf["id"] + "-rilievo"
    nome_file = rid + ".pmtiles"
    percorso = os.path.join(uscita, nome_file)
    w, s, e, n = area.bounds
    with open(percorso, "wb") as f:
        wr = Writer(f)
        for tid, pos, lung in sorted(voci):
            wr.write_tile(tid, pezzo(pos, lung))
        wr.finalize({
            "tile_type": TileType.WEBP, "tile_compression": Compression.NONE,
            "min_lon_e7": int(w * 1e7), "min_lat_e7": int(s * 1e7), "max_lon_e7": int(e * 1e7), "max_lat_e7": int(n * 1e7),
            "center_zoom": 8, "center_lon_e7": int((w + e) / 2 * 1e7), "center_lat_e7": int((s + n) / 2 * 1e7),
        }, {
            "name": "TacNav " + rid, "encoding": "terrarium", "tileSize": 512,
            "attribution": "© Mapterhorn (https://mapterhorn.com/attribution)",
            "tacnav": {"id": rid, "data": data},
        })
    byte = os.path.getsize(percorso)
    if byte >= LIMITE_FILE:
        os.remove(percorso)
        sys.exit(f"{nome_file}: {byte:,} byte, troppo grande per una release di GitHub")
    sha = hashlib.sha256()
    with open(percorso, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            sha.update(b)
    voce = {
        "id": rid, "tipo": "rilievo", "regione": conf["id"], "nome": conf["nome"], "file": nome_file,
        "url": url_base + nome_file, "byte": byte, "sha256": sha.hexdigest(), "data": data, "zoom": zmax,
        "ovest": round(w, 4), "sud": round(s, 4), "est": round(e, 4), "nord": round(n, 4),
    }
    with open(os.path.join(uscita, rid + ".json"), "w") as f:
        json.dump(voce, f, ensure_ascii=False)
    print(f"{nome_file}: {byte:,} byte in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
