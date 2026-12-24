"""Generate BOMs (CSV per board + one XLSX workbook) from the same board definitions that generate the KiCad files.
Run: python make_bom.py   (needs openpyxl)  -> ../../bom/"""
import csv, os, sys
from collections import OrderedDict
sys.path.insert(0, os.path.dirname(__file__))
import boards

OUT = os.path.join(os.path.dirname(__file__), "..", "..", "bom")
os.makedirs(OUT, exist_ok=True)

COLS = ["Item", "Qty", "References", "Value", "Description", "Manufacturer", "MPN", "Footprint",
        "Unit cost @1k (USD)", "Extended (USD)", "Single source", "Notes"]

def natkey(r):
    import re
    m = re.match(r"([A-Za-z]+)(\d+)", r)
    return (m.group(1), int(m.group(2))) if m else (r, 0)

def bom_rows(b):
    groups = OrderedDict()
    for p in b.parts:
        if p.footprint is None or p.footprint == "" or p.ref.startswith("#") or p.ref.startswith("FLG"):
            continue
        if p.dnp:
            key = ("DNP", p.value, p.footprint)
        else:
            key = (p.mpn, p.value, p.footprint)
        g = groups.setdefault(key, dict(refs=[], p=p))
        g["refs"].append(p.ref)
    rows = []
    for (mpn, val, fp), g in groups.items():
        p = g["p"]
        refs = sorted(g["refs"], key=natkey)
        qty = 0 if p.dnp else len(refs)
        tp = p.ref.startswith("TP") or "TestPoint" in (p.footprint or "")
        cost = 0.0 if tp else p.cost
        rows.append(dict(qty=qty, refs=" ".join(refs), value=val, desc=p.desc or "", mfr=p.mfr or "",
                         mpn=("DNP - " + (p.mpn or "")) if p.dnp else (p.mpn or ""), fp=fp or "", unit=cost,
                         ext=cost * qty, ss="YES" if p.single_source else "", notes=p.note or ("Test pad, no part" if tp else "")))
    for e in getattr(b, "extra_bom", []):
        rows.append(dict(qty=e["qty"], refs=e["ref"], value=e["value"], desc=e["desc"], mfr=e["mfr"], mpn=e["mpn"], fp="",
                         unit=e["cost"], ext=e["cost"] * e["qty"], ss="", notes="non-electrical / service"))
    order = {"U": 0, "Y": 1, "AE": 2, "J": 3, "BT": 4, "D": 5, "Q": 6, "F": 7, "L": 8, "C": 9, "R": 10, "TH": 11, "SW": 12, "TP": 20}
    def rk(r):
        import re
        m = re.match(r"[A-Za-z]+", r["refs"])
        return (order.get(m.group(0) if m else "", 15), natkey(r["refs"].split()[0]))
    rows.sort(key=rk)
    return rows

def write_csv(name, rows):
    path = os.path.join(OUT, "%s_BOM.csv" % name)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        for i, r in enumerate(rows, 1):
            w.writerow([i, r["qty"], r["refs"], r["value"], r["desc"], r["mfr"], r["mpn"], r["fp"],
                        "%.4f" % r["unit"], "%.4f" % r["ext"], r["ss"], r["notes"]])
        w.writerow([])
        w.writerow(["", "", "", "", "TOTAL per board @1k", "", "", "", "", "%.2f" % sum(r["ext"] for r in rows)])
    return path

def main():
    blds = [("node", boards.build_node(), 7), ("dongle", boards.build_dongle(), 1), ("dock", boards.build_dock(), 1)]
    allrows = {}
    for name, b, n in blds:
        rows = bom_rows(b)
        allrows[name] = (rows, n)
        write_csv(name, rows)
        tot = sum(r["ext"] for r in rows)
        print("%-7s lines %3d  placements %3d  cost/board $%.2f  single-source lines: %s" % (
            name, len(rows), sum(r["qty"] for r in rows if r["fp"]), tot,
            ", ".join(r["mpn"] for r in rows if r["ss"])))
    # XLSX
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    hdr = Font(bold=True, color="FFFFFF")
    fill = PatternFill("solid", fgColor="1F3864")
    ssfill = PatternFill("solid", fgColor="FCE4D6")
    ws.append(["Wireless IMU strap - BOM summary (1k-unit pricing; distributor list prices at qty 1k, estimates marked EST)"])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append([])
    ws.append(["Board", "Cost per board (USD)", "Boards per system", "Cost per system (USD)", "Requirement"])
    for c in ws[3]:
        c.font, c.fill = hdr, fill
    r0 = 4
    for i, (name, (rows, n)) in enumerate(allrows.items()):
        rr = r0 + i
        ws.append([name, "='%s'!J%d" % (name, len(rows) + 3), n, "=B%d*C%d" % (rr, rr),
                   "R19: node <= $30 @1k excl. enclosure" if name == "node" else ""])
    rt = r0 + len(allrows)
    ws.append(["System (7 nodes + dongle + dock)", "", "", "=SUM(D%d:D%d)" % (r0, rt - 1), ""])
    ws.cell(rt, 1).font = Font(bold=True)
    ws.cell(rt, 4).font = Font(bold=True)
    ws.append([])
    nrows = allrows["node"][0]
    enc_lines = [i + 2 for i, r in enumerate(nrows) if r["refs"] in ("ENC1", "LP1")]
    ws.append(["Node cost excl. enclosure (R19 basis)", "=B%d-%s" % (r0, "-".join("node!J%d" % k for k in enc_lines))])
    ws.append(["Node margin vs R19 ($30)", "=30-B%d" % (rt + 2)])
    ws.cell(rt + 3, 2).number_format = "$#,##0.00"
    ws.append([])
    ws.append(["Single-source parts are highlighted orange on each board sheet; mitigation is in the design note section 5."])
    for col, wdt in zip("ABCDE", (34, 22, 18, 22, 26)):
        ws.column_dimensions[col].width = wdt
    for rr in range(r0, rt + 1):
        for cc in (2, 4):
            ws.cell(rr, cc).number_format = "$#,##0.00"
    ws.cell(rt + 2, 2).number_format = "$#,##0.00"
    for name, (rows, n) in allrows.items():
        s = wb.create_sheet(name)
        s.append(COLS)
        for c in s[1]:
            c.font, c.fill = hdr, fill
            c.alignment = Alignment(wrap_text=True, vertical="center")
        for i, r in enumerate(rows, 1):
            rr = i + 1
            s.append([i, r["qty"], r["refs"], r["value"], r["desc"], r["mfr"], r["mpn"], r["fp"], r["unit"],
                      "=B%d*I%d" % (rr, rr), r["ss"], r["notes"]])
            s.cell(rr, 9).number_format = "$#,##0.0000"
            s.cell(rr, 10).number_format = "$#,##0.0000"
            if r["ss"]:
                for c in s[rr]:
                    c.fill = ssfill
        tr = len(rows) + 3
        s.cell(tr, 5, "TOTAL per board @1k").font = Font(bold=True)
        s.cell(tr, 10, "=SUM(J2:J%d)" % (len(rows) + 1)).font = Font(bold=True)
        s.cell(tr, 10).number_format = "$#,##0.00"
        for col, wdt in zip("ABCDEFGHIJKL", (6, 6, 30, 22, 44, 22, 30, 40, 12, 12, 10, 28)):
            s.column_dimensions[col].width = wdt
        s.freeze_panes = "A2"
    p = os.path.join(OUT, "IMUStrap_BOM.xlsx")
    wb.save(p)
    print("wrote", p)

if __name__ == "__main__":
    main()
