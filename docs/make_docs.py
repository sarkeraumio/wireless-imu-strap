# -*- coding: utf-8 -*-
"""Build the written deliverables: System_Design_Note.html/.pdf, Compliance_Matrix.html/.xlsx/.pdf, Verification_Plan.html/.pdf.
Run with a python that has openpyxl; PDFs are printed with Microsoft Edge headless."""
import html, json, os, re, subprocess, datetime, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from content import COMPLIANCE, VERIFICATION

D = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(D)
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
E = html.escape

# ---- consistency checks against the computed budgets ---------------------------------------------------------
bj = json.load(open(os.path.join(ROOT, "analysis", "budgets_out.json")))
mj = json.load(open(os.path.join(ROOT, "mechanical", "node_mass.json")))
mcA = bj["mc"]["A: 2 Mbps / 2.5 ms (default)"]
checks = [("p95", round(mcA["p95"], 1), 8.7), ("p999", round(mcA["p999"], 1), 17.7), ("pair worst", round(bj["sync_pair_worst_us"]), 207),
          ("pair p99", round(bj["sync_pair_p99_us"]), 149), ("holdover", round(bj["holdover_us"]), 249), ("charge", round(bj["charge_min"]), 61),
          ("mass", round(mj["mass_g"]["total"], 1), 6.5), ("height", round(mj["envelope_mm"][2], 1), 8.3)]
for n, got, quoted in checks:
    assert abs(got - quoted) < 1e-6, "%s: computed %s, quoted %s" % (n, got, quoted)

# ---- block diagram ---------------------------------------------------------------------------------------------
def box(x, y, w, h, title, lines=(), fill="#eaf0fa", stroke="#1F3864", tsize=10):
    s = ['<rect x="%g" y="%g" width="%g" height="%g" rx="4" fill="%s" stroke="%s" stroke-width="1.2"/>' % (x, y, w, h, fill, stroke),
         '<text x="%g" y="%g" font-size="%g" font-weight="600" text-anchor="middle" fill="#1F3864">%s</text>' % (x + w / 2, y + 13, tsize, E(title))]
    for i, l in enumerate(lines):
        s.append('<text x="%g" y="%g" font-size="7.6" text-anchor="middle" fill="#333">%s</text>' % (x + w / 2, y + 25 + 9.5 * i, E(l)))
    return "".join(s)

def arrow(x1, y1, x2, y2, label="", color="#2E5597", dash=False, lx=None, ly=None, anchor="middle"):
    s = '<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="1.4" %s marker-end="url(#ah)"/>' % (
        x1, y1, x2, y2, color, 'stroke-dasharray="4,3"' if dash else "")
    if label:
        s += '<text x="%g" y="%g" font-size="7.4" fill="%s" text-anchor="%s">%s</text>' % (
            lx if lx is not None else (x1 + x2) / 2, ly if ly is not None else (y1 + y2) / 2 - 3, color, anchor, E(label))
    return s

def block_svg():
    W, H = 760, 330
    s = ['<svg viewBox="0 0 %d %d" width="100%%" xmlns="http://www.w3.org/2000/svg">' % (W, H),
         '<defs><marker id="ah" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,0 L7,3.5 L0,7 z" fill="#2E5597"/></marker></defs>']
    # node outline
    s.append('<rect x="4" y="4" width="372" height="236" rx="6" fill="none" stroke="#7a8aa8" stroke-dasharray="5,3"/>')
    s.append('<text x="12" y="18" font-size="10" font-weight="700" fill="#1F3864">IMU node ×7 (identical PCB, 25 × 20 mm, 4-layer)</text>')
    s.append(box(14, 28, 104, 62, "BNO085", ["cal. accel + gyro 200 Hz", "32.768 kHz XTAL", "H_INTN, SPI 3 MHz"]))
    s.append(box(150, 28, 112, 90, "nRF52833", ["Cortex-M4 64 MHz, 128 kB RAM", "RADIO 2M/1M +8 dBm", "PPI+TIMER timestamping", "USB FS (dock upload)", "SAADC VBAT gauge"], fill="#dfe8f7"))
    s.append(box(14, 108, 104, 50, "W25Q512JV", ["64 MiB NOR log", "SPI 8 MHz"]))
    s.append(box(290, 28, 78, 54, "Chip antenna", ["2450AT18B100E", "π match"]))
    s.append(box(150, 126, 112, 40, "TPS62840 buck", ["3.0 V rail, 60 nA Iq"]))
    s.append(box(14, 176, 104, 56, "BQ25180", ["charger + power path", "I²C ICHG 70/140 mA", "NTC, ship mode"]))
    s.append(box(150, 196, 112, 38, "LiPo 140 mAh", ["4 × 20 × 25 mm, PCM"], fill="#fff2d6", stroke="#a06a00"))
    s.append(box(290, 120, 78, 70, "Dock pads ×4", ["VIN D− D+ GND", "ENIG, unbiased", "off-dock (R17)", "USBLC6 ESD"]))
    s.append(arrow(118, 52, 148, 52, "SPI", lx=133, ly=48))
    s.append(arrow(118, 72, 148, 72, "H_INTN", lx=133, ly=68))
    s.append(arrow(148, 112, 118, 130, "SPI", lx=124, ly=118, anchor="start"))
    s.append(arrow(262, 55, 288, 55))
    s.append(arrow(206, 196, 206, 167))
    s.append(arrow(206, 126, 206, 120))
    s.append(arrow(118, 205, 148, 212))
    s.append(arrow(118, 190, 148, 160))
    s.append(arrow(288, 181, 120, 181, "VIN 4.6 V", lx=275, ly=177, anchor="end"))
    s.append(arrow(288, 136, 264, 108, "USB D±", lx=294, ly=108, anchor="start"))
    # dongle
    s.append('<rect x="420" y="4" width="186" height="140" rx="6" fill="none" stroke="#7a8aa8" stroke-dasharray="5,3"/>')
    s.append('<text x="428" y="18" font-size="10" font-weight="700" fill="#1F3864">USB receiver dongle</text>')
    s.append(box(430, 28, 166, 64, "nRF52840", ["TDMA master + beacon (sync ref.)", "ACK bitmap, mode A/B, hopping", "USB FS bulk → host every 1 ms"], fill="#dfe8f7"))
    s.append(box(430, 100, 166, 38, "SKY13351 + 2 chip antennas", ["orthogonal, selection diversity"]))
    s.append(box(640, 40, 112, 70, "Host", ["PC / phone (OTG)", "merge live + backfill", "offline sync refit"], fill="#eef7ee", stroke="#2f7a3a"))
    s.append(arrow(598, 60, 638, 70, "USB", lx=618, ly=58))
    s.append(arrow(370, 52, 428, 52, "2.4 GHz", lx=399, ly=46))
    s.append('<text x="399" y="36" font-size="7.4" fill="#2E5597" text-anchor="middle">≤10 m</text>')
    s.append(arrow(428, 70, 370, 70, "beacon + ACK", lx=399, ly=82))
    # dock
    s.append('<rect x="420" y="160" width="336" height="164" rx="6" fill="none" stroke="#7a8aa8" stroke-dasharray="5,3"/>')
    s.append('<text x="428" y="174" font-size="10" font-weight="700" fill="#1F3864">7-slot dock (charging + USB upload)</text>')
    s.append(box(430, 184, 96, 60, "USB-C sink", ["5.1 k Rd, PTC 2 A", "CC detect (TLV7041)", "gates slots 4-7"]))
    s.append(box(540, 184, 96, 60, "2 × USB2514B", ["MTT hubs", "7 downstream ports"]))
    s.append(box(650, 184, 98, 60, "Slot ×7", ["TPS2051C 0.5 A", "Schottky 5→4.6 V", "ESD, 4 pogo pins"]))
    s.append(box(430, 256, 206, 60, "AP2112K 3.3 V", ["hub supply; LEDs: power / limited source"]))
    s.append(box(650, 256, 98, 60, "Host PC", ["upload 7 × 2 h", "≈ 48 s (R10)"], fill="#eef7ee", stroke="#2f7a3a"))
    s.append(arrow(526, 214, 538, 214))
    s.append(arrow(636, 214, 648, 214))
    s.append(arrow(586, 256, 586, 246))
    s.append(arrow(696, 256, 650, 230, "", dash=True))
    s.append(arrow(418, 290, 372, 165, "", dash=True))
    s.append('<text x="424" y="155" font-size="7.4" fill="#2E5597">◄ dock pogo pins: VIN, D±, GND (charge + USB upload)</text>')
    s.append('<text x="12" y="256" font-size="8" fill="#333">Offline: lowest-position node becomes beacon master; all nodes log beacons as sync records.</text>')
    s.append('<text x="12" y="268" font-size="8" fill="#333">Data per sample: 16 B (6 × int16 + 2 × 16-bit µs offsets); page 256 B = header + 15 records, CRC16.</text>')
    s.append('<text x="12" y="280" font-size="8" fill="#333">Live path latency: sample → BNO085 (1-3.7 ms) → SPI → slot (≤2.5 ms) → air → USB (≤1 ms) → host.</text>')
    s.append("</svg>")
    return '<figure style="margin:2pt 0">%s<figcaption>Fig 1. System block diagram and data flow</figcaption></figure>' % "".join(s)

# ---- tiny markdown -> html (headings, tables, bullets, bold, paragraphs) ------------------------------------------
def inline(t):
    t = E(t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"_(.+?)_", r"<i>\1</i>", t)
    return t

def md2html(md):
    out, tbl, ul = [], [], False
    lines = md.splitlines()
    def flush_tbl():
        if not tbl:
            return
        rows = [r for r in tbl if not re.match(r"^\|[-| :]+\|$", r)]
        h = "<table>"
        for i, r in enumerate(rows):
            cells = [c.strip() for c in r.strip("|").split("|")]
            tag = "th" if i == 0 else "td"
            h += "<tr>" + "".join("<%s>%s</%s>" % (tag, inline(c), tag) for c in cells) + "</tr>"
        out.append(h + "</table>")
        tbl.clear()
    for l in lines:
        if l.startswith("|"):
            tbl.append(l)
            continue
        flush_tbl()
        if l.startswith("- "):
            if not ul:
                out.append("<ul>")
                ul = True
            out.append("<li>%s</li>" % inline(l[2:]))
            continue
        if ul:
            out.append("</ul>")
            ul = False
        if l.startswith("# "):
            continue
        if l.startswith("### "):
            out.append("<h3>%s</h3>" % inline(l[4:]))
        elif l.startswith("## "):
            out.append("<h3>%s</h3>" % inline(l[3:]))
        elif l.strip():
            out.append("<p>%s</p>" % inline(l))
    flush_tbl()
    if ul:
        out.append("</ul>")
    return "\n".join(out)

# ---- compliance / verification html ----------------------------------------------------------------------------
def compliance_html():
    h = ['<table class="small"><tr><th style="width:4%">ID</th><th style="width:12%">Requirement</th><th style="width:30%">How it is met</th>'
         '<th style="width:20%">Evidence</th><th style="width:11%">Margin</th><th style="width:15%">Residual risk</th><th style="width:8%">Status</th></tr>']
    for row in COMPLIANCE:
        i, req, how, ev, mar, risk, st = row
        cls = "ok" if st.startswith(("Met", "Path", "Reported")) and "thin" not in st and "not yet" not in st else "warn"
        h.append("<tr><td><b>%s</b></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td class='%s'>%s</td></tr>" % (
            E(i), E(req), E(how), E(ev), E(mar), E(risk), cls, E(st)))
    return "".join(h) + "</table>"

def verification_html():
    h = []
    for vid, title, setup, steps, crit in VERIFICATION:
        h.append("<h3>%s - %s</h3><p><b>Set-up:</b> %s</p><ol class='small'>%s</ol><p><b>Pass criteria:</b> %s</p>" % (
            E(vid), E(title), E(setup), "".join("<li>%s</li>" % E(s) for s in steps), E(crit)))
    h.append("<h3>Instruments</h3><p class='small'>Joulescope JS220 or Qoitech Otii Arc (current), Saleae Logic Pro 16 (timing, 500 MS/s), "
             "nRF Sniffer / second dongle in promiscuous mode (packet capture), NanoVNA-H4 or Keysight E5063A + body phantom (antenna), "
             "FLIR E8 + type-T thermocouples + Pico TC-08 (temperature), climate chamber 15-40 °C, impact hammer / shaker table (sync), "
             "anechoic chamber time at the pre-scan house (TRP, pattern).</p>")
    h.append("<h3>Sequencing</h3><p class='small'>Week 1: bring-up, VNA tune, current per state (VP-R14 part 1). Week 2: thermal (VP-R16), "
             "sync bench (VP-R11). Week 3: range/body (VP-R13) and live-loss sessions (VP-R7), then runtime run-down. Any failure "
             "feeds the budget model (analysis/budgets.py) before the next board spin.</p>")
    return "\n".join(h)

STANDALONE_HEAD = None

def standalone(title, body):
    tpl = open(os.path.join(D, "design_note_template.html"), encoding="utf-8").read()
    head = tpl.split("<body>")[0].replace("Wireless IMU Strap - System Design Note", title)
    head = head.replace("size: A4;", "size: A4 landscape;") if "Compliance" in title else head
    return head + "<body><h1>%s</h1><div class='sub'>Wireless IMU strap · Rev A · %s</div>%s</body></html>" % (
        E(title), datetime.date.today().isoformat(), body)

def to_pdf(src, dst):
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files",
                    "--print-to-pdf=%s" % dst, "file:///" + src.replace("\\", "/")], check=True, timeout=180,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def compliance_xlsx(path):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    wb = Workbook()
    ws = wb.active
    ws.title = "Compliance"
    cols = ["ID", "Requirement", "How it is met", "Evidence", "Margin", "Residual risk", "Status"]
    ws.append(cols)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F3864")
    for row in COMPLIANCE:
        ws.append(list(row))
    for col, w in zip("ABCDEFG", (6, 26, 70, 45, 26, 40, 16)):
        ws.column_dimensions[col].width = w
    for r in ws.iter_rows(min_row=2):
        for c in r:
            c.alignment = Alignment(wrap_text=True, vertical="top")
        st = r[6].value
        r[6].fill = PatternFill("solid", fgColor="FCE4D6" if ("thin" in st or "not yet" in st) else "E2EFDA")
    ws.freeze_panes = "B2"
    wb.save(path)

def main():
    today = datetime.date.today().isoformat()
    tpl = open(os.path.join(D, "design_note_template.html"), encoding="utf-8").read()
    budgets = md2html(open(os.path.join(ROOT, "analysis", "budgets_out.md"), encoding="utf-8").read())
    note = (tpl.replace("{{DATE}}", today).replace("{{BLOCK}}", block_svg()).replace("{{BUDGETS}}", budgets)
               .replace("{{COMPLIANCE}}", compliance_html()).replace("{{VERIFICATION}}", verification_html()))
    p = os.path.join(D, "System_Design_Note.html")
    open(p, "w", encoding="utf-8").write(note)
    to_pdf(p, os.path.join(D, "System_Design_Note.pdf"))
    p = os.path.join(D, "Compliance_Matrix.html")
    open(p, "w", encoding="utf-8").write(standalone("Compliance Matrix (R1-R20, O1-O3)", compliance_html()))
    to_pdf(p, os.path.join(D, "Compliance_Matrix.pdf"))
    compliance_xlsx(os.path.join(D, "Compliance_Matrix.xlsx"))
    p = os.path.join(D, "Verification_Plan.html")
    open(p, "w", encoding="utf-8").write(standalone("Verification Plan (R7, R11, R13, R14, R16)", verification_html()))
    to_pdf(p, os.path.join(D, "Verification_Plan.pdf"))
    from pypdf import PdfReader
    for n in ("System_Design_Note", "Compliance_Matrix", "Verification_Plan"):
        print(n, len(PdfReader(os.path.join(D, n + ".pdf")).pages), "pages")

if __name__ == "__main__":
    main()
