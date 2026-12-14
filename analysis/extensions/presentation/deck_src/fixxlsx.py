"""Fix pptxgenjs single-series chart workbooks: table ref has a stray apostrophe (A1:B23') that Keynote rejects."""
import sys, zipfile, io, re, shutil
src = sys.argv[1]; tmp = src + ".tmp"
zin = zipfile.ZipFile(src); zout = zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED)
n = 0
for it in zin.infolist():
    data = zin.read(it.filename)
    if it.filename.startswith("ppt/embeddings/") and it.filename.endswith(".xlsx"):
        xi = zipfile.ZipFile(io.BytesIO(data)); buf = io.BytesIO(); xo = zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED)
        for j in xi.infolist():
            d = xi.read(j.filename)
            if j.filename.startswith("xl/tables/"):
                s = d.decode(); s2 = re.sub(r'ref="([A-Z]+\d+:[A-Z]+\d+)\'"', r'ref="\1"', s)
                n += s2 != s; d = s2.encode()
            xo.writestr(j, d)
        xo.close(); data = buf.getvalue()
    zout.writestr(it, data)
zout.close(); shutil.move(tmp, src); print(f"fixed {n} workbook table refs")
