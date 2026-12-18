"""Toglie i doppioni da un file OSM ordinato (estratti di paesi vicini uniti con osmium merge):
tiene la prima copia di ogni oggetto (stesso tipo e id)."""
import sys, osmium
src, dst = sys.argv[1], sys.argv[2]
w = osmium.SimpleWriter(dst, overwrite=True)
last = None; kept = dropped = 0
for o in osmium.FileProcessor(src):
    key = (o.type_str(), o.id)
    if key == last:
        dropped += 1
        continue
    last = key
    w.add(o); kept += 1
w.close()
print(f"tenuti {kept}, doppioni tolti {dropped}")
