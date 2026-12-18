#!/usr/bin/env python3
"""Unisce la carta OpenMapTiles di una regione e il suo file dei sentieri in un solo PMTiles.

Le tile dei due archivi sono MVT compressi con gzip. Un MVT è una lista di livelli: due tile con
livelli diversi si uniscono mettendo una dopo l'altra le due tile decompresse. La carta ha i livelli
di OpenMapTiles, i sentieri hanno "sentieri" e "percorsi" (zoom 12-14).

Se la regione ha delle parti (es. Italia Nord, Centro, Sud), si fa un file per parte: ogni parte ha
le tile che toccano la sua fascia di latitudine (più SOVRAPPOSIZIONE gradi per lato).
Per ogni file scrive anche <id>.json con i dati per l'indice carte.json.

Uso: unisci.py carta.pmtiles sentieri.pmtiles regione.json cartella_uscita data url_base
"""
import gzip
import hashlib
import json
import math
import mmap
import os
import sys

from pmtiles.tile import Compression, deserialize_directory, deserialize_header, tileid_to_zxy
from pmtiles.writer import Writer

SOVRAPPOSIZIONE = 0.1


def apri(percorso):
    f = open(percorso, "rb")
    m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    h = deserialize_header(m[0:127])
    if h["tile_compression"] != Compression.GZIP:
        sys.exit(f"{percorso}: le tile devono essere compresse con gzip")
    return m, h


def metadati(m, h):
    b = m[h["metadata_offset"]:h["metadata_offset"] + h["metadata_length"]]
    if h["internal_compression"] == Compression.GZIP:
        b = gzip.decompress(b)
    return json.loads(b)


def tile(m, h):
    """(id della tile, posizione, lunghezza) di tutte le tile, in ordine di id."""
    def giro(off, lung):
        for e in deserialize_directory(m[off:off + lung]):
            if e.run_length > 0:
                for i in range(e.run_length):
                    yield e.tile_id + i, h["tile_data_offset"] + e.offset, e.length
            else:
                yield from giro(h["leaf_directory_offset"] + e.offset, e.length)
    return giro(h["root_offset"], h["root_length"])


def unite(a, b):
    """Le due liste di tile, insieme e in ordine di id: (id, tile della carta o None, dei sentieri o None)."""
    sa, sb = next(a, None), next(b, None)
    while sa is not None or sb is not None:
        if sb is None or (sa is not None and sa[0] < sb[0]):
            yield sa[0], sa, None
            sa = next(a, None)
        elif sa is None or sb[0] < sa[0]:
            yield sb[0], None, sb
            sb = next(b, None)
        else:
            yield sa[0], sa, sb
            sa, sb = next(a, None), next(b, None)


def lat(y, z):
    return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / (1 << z)))))


def main():
    carta, sentieri, regione, uscita, data, url_base = sys.argv[1:7]
    conf = json.loads(regione)
    os.makedirs(uscita, exist_ok=True)
    ma, ha = apri(carta)
    mb, hb = apri(sentieri)
    ovest, sud, est, nord = (ha["min_lon_e7"] / 1e7, ha["min_lat_e7"] / 1e7, ha["max_lon_e7"] / 1e7, ha["max_lat_e7"] / 1e7)

    parti = conf.get("parti") or [{"id": conf["id"], "nome": conf["nome"]}]
    for p in parti:
        p["s"] = max(sud, p.get("sud", -90.0))
        p["n"] = min(nord, p.get("nord", 90.0))
        p["file"] = p["id"] + ".pmtiles"
        p["out"] = open(os.path.join(uscita, p["file"]), "wb")
        p["w"] = Writer(p["out"])
    divise = len(parti) > 1

    unite_n = 0
    for tid, ta, tb in unite(tile(ma, ha), tile(mb, hb)):
        if ta is not None and tb is not None:
            dati = gzip.compress(gzip.decompress(ma[ta[1]:ta[1] + ta[2]]) + gzip.decompress(mb[tb[1]:tb[1] + tb[2]]),
                                 compresslevel=6, mtime=0)
            unite_n += 1
        elif ta is not None:
            dati = ma[ta[1]:ta[1] + ta[2]]
        else:
            dati = mb[tb[1]:tb[1] + tb[2]]
        if divise:
            z, _, y = tileid_to_zxy(tid)
            t_nord, t_sud = lat(y, z), lat(y + 1, z)
            for p in parti:
                if t_sud < p["n"] + SOVRAPPOSIZIONE and t_nord > p["s"] - SOVRAPPOSIZIONE:
                    p["w"].write_tile(tid, dati)
        else:
            parti[0]["w"].write_tile(tid, dati)

    meta = metadati(ma, ha)
    livelli = meta.get("vector_layers", []) + metadati(mb, hb).get("vector_layers", [])
    for p in parti:
        h = dict(ha)
        h["min_lat_e7"] = int(p["s"] * 1e7)
        h["max_lat_e7"] = int(p["n"] * 1e7)
        h["center_lat_e7"] = int((p["s"] + p["n"]) / 2 * 1e7)
        h["center_lon_e7"] = int((ovest + est) / 2 * 1e7)
        m = dict(meta)
        m["vector_layers"] = livelli
        m["name"] = "TacNav " + p["id"]
        m["tacnav"] = {"id": p["id"], "data": data}
        p["w"].finalize(h, m)
        p["out"].close()
        percorso = os.path.join(uscita, p["file"])
        sha = hashlib.sha256()
        with open(percorso, "rb") as f:
            for blocco in iter(lambda: f.read(1 << 20), b""):
                sha.update(blocco)
        voce = {
            # Le parti della stessa regione hanno le stesse tile dove si toccano: l'app ne legge una sola.
            "id": p["id"], "regione": conf["id"], "nome": p["nome"], "file": p["file"], "url": url_base + p["file"],
            "byte": os.path.getsize(percorso), "sha256": sha.hexdigest(), "data": data,
            "ovest": round(ovest, 4), "sud": round(p["s"], 4), "est": round(est, 4), "nord": round(p["n"], 4),
        }
        with open(os.path.join(uscita, p["id"] + ".json"), "w") as f:
            json.dump(voce, f, ensure_ascii=False)
        print(f"{p['file']}: {voce['byte']:,} byte")
    print(f"Tile unite (carta + sentieri): {unite_n:,}")


if __name__ == "__main__":
    main()
