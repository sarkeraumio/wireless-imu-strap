"""
kigen - tiny KiCad 10 schematic generator used for the strap boards.

Each board is described as a list of parts (symbol, footprint, pin->net map, sheet,
MPN, cost). This module writes:
  * a hierarchical KiCad schematic (root sheet + one sub-sheet per functional block),
    every pin connected through a short wire stub and a net label (local label for nets
    that stay on one sheet, global label for nets that cross sheets),
  * a project symbol library (IMUStrap.kicad_sym) holding the custom symbols,
  * <board>.netlist.json consumed by pcbgen.py (runs inside KiCad's python for pcbnew).

Library symbols (nRF52833, USB2514B, Device:R ...) are copied verbatim from the KiCad 10
standard libraries so pin numbers and electrical types are the vetted library ones.
"""
import os, re, uuid, json, math, datetime

KSYM = r"C:\Program Files\KiCad\10.0\share\kicad\symbols"
SCH_VERSION = "20260306"
GRID = 2.54

def uid():
    return str(uuid.uuid4())

def snap(v, g=1.27):
    return round(round(v / g) * g, 4)

def block_at(t, i):
    d = 0
    j = i
    n = len(t)
    in_str = False
    while j < n:
        c = t[j]
        if c == '"' and t[j - 1] != '\\':
            in_str = not in_str
        elif not in_str:
            if c == '(':
                d += 1
            elif c == ')':
                d -= 1
                if d == 0:
                    return t[i:j + 1]
        j += 1
    raise ValueError("unbalanced")

def esc(s):
    return s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')

# ---------------------------------------------------------------------------------------
# Symbols
# ---------------------------------------------------------------------------------------
class Sym:
    """lib_id, embedded text, pins[num] = dict(x,y,ang,type,name), bbox (x0,y0,x1,y1) lib coords"""
    def __init__(self, lib_id, text, pins, bbox):
        self.lib_id, self.text, self.pins, self.bbox = lib_id, text, pins, bbox

_lib_cache = {}

def _lib_text(lib):
    if lib not in _lib_cache:
        _lib_cache[lib] = open(os.path.join(KSYM, lib + ".kicad_sym"), encoding="utf8").read()
    return _lib_cache[lib]

def _find_symbol(t, name):
    m = re.search(r'\(symbol "' + re.escape(name) + r'"\s', t)
    if not m:
        raise KeyError(name)
    return block_at(t, m.start())

def _parse_pins(text):
    pins = {}
    for m in re.finditer(r'\(pin (\w+) (\w+)', text):
        b = block_at(text, m.start())
        at = re.search(r'\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)', b)
        name = re.search(r'\(name "([^"]*)"', b).group(1)
        num = re.search(r'\(number "([^"]*)"', b).group(1)
        hidden = '(hide yes)' in b.split('(name')[0] or re.search(r'\(pin \w+ \w+ hide', b) is not None
        pins.setdefault(num, dict(x=float(at.group(1)), y=float(at.group(2)), ang=float(at.group(3) or 0),
                                  type=m.group(1), name=name, hidden=hidden))
    return pins

def _bbox(text, pins):
    xs, ys = [], []
    for m in re.finditer(r'\((?:start|end|xy|center) ([-\d.]+) ([-\d.]+)\)', text):
        xs.append(float(m.group(1))); ys.append(float(m.group(2)))
    for p in pins.values():
        xs.append(p['x']); ys.append(p['y'])
    if not xs:
        return (-2.54, -2.54, 2.54, 2.54)
    return (min(xs), min(ys), max(xs), max(ys))

def lib_symbol(lib, name):
    t = _lib_text(lib)
    blk = _find_symbol(t, name)
    ext = re.search(r'\(extends "([^"]*)"\)', blk)
    if ext:
        parent = ext.group(1)
        pblk = _find_symbol(t, parent)
        if re.search(r'\(extends "', pblk):
            raise ValueError("double extends not supported")
        body = pblk
        body = body.replace('(symbol "%s_' % parent, '(symbol "%s_' % name)
        body = body.replace('(symbol "%s"' % parent, '(symbol "%s:%s"' % (lib, name), 1)
        # replace the parent's top-level properties with the child's complete property set
        def top_props(s):
            out = []
            for m in re.finditer(r'\(property "', s):
                b = block_at(s, m.start())
                out.append((m.start(), b))
            return out
        child_props = [b for _, b in top_props(blk)]
        pprops = top_props(body)
        if pprops:
            first = pprops[0][0]
            last_end = pprops[-1][0] + len(pprops[-1][1])
            body = body[:first] + "\n".join(child_props) + body[last_end:]
        text = body
    else:
        text = blk.replace('(symbol "%s"' % name, '(symbol "%s:%s"' % (lib, name), 1)
    pins = _parse_pins(text)
    return Sym("%s:%s" % (lib, name), text, pins, _bbox(text, pins))

def custom_symbol(name, left, right=(), top=(),bottom=(), width=None, ref="U", lib="IMUStrap"):
    """left/right/top/bottom: lists of (number, name, etype) ; None entry = spacer"""
    pl = 2.54
    n = max(len(left), len(right), 1)
    h = (n + 1) * GRID
    maxname_l = max([len(p[1]) for p in left if p] + [0])
    maxname_r = max([len(p[1]) for p in right if p] + [0])
    w = width or max(10.16, snap((maxname_l + maxname_r) * 1.0 + 6, GRID * 2))
    nt = max(len(top), len(bottom))
    if nt:
        w = max(w, snap((nt + 1) * GRID, GRID * 2))
    w = snap(w, GRID * 2)
    h = snap(h, GRID * 2)
    if nt:
        h = max(h, snap(h + 2 * GRID, GRID * 2))
    x0, x1, y0, y1 = -w / 2, w / 2, -h / 2, h / 2
    pins_txt = []
    pins = {}
    def pin(num, pname, et, x, y, ang):
        pins_txt.append(
            '(pin %s line (at %s %s %d) (length %s) (name "%s" (effects (font (size 1.016 1.016)))) '
            '(number "%s" (effects (font (size 1.016 1.016)))))' % (et, fmt(x), fmt(y), ang, fmt(pl), esc(pname), esc(num)))
        pins[num] = dict(x=x, y=y, ang=ang, type=et, name=pname, hidden=False)
    ytop = y1 - GRID
    for i, p in enumerate(left):
        if p:
            pin(p[0], p[1], p[2], x0 - pl, snap(ytop - i * GRID, GRID), 0)
    for i, p in enumerate(right):
        if p:
            pin(p[0], p[1], p[2], x1 + pl, snap(ytop - i * GRID, GRID), 180)
    xl = -((len(top) - 1) * GRID) / 2
    for i, p in enumerate(top):
        if p:
            pin(p[0], p[1], p[2], snap(xl + i * GRID, GRID), y1 + pl, 270)
    xl = -((len(bottom) - 1) * GRID) / 2
    for i, p in enumerate(bottom):
        if p:
            pin(p[0], p[1], p[2], snap(xl + i * GRID, GRID), y0 - pl, 90)
    text = (
        '(symbol "%s:%s" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n'
        ' (property "Reference" "%s" (at 0 %s 0) (effects (font (size 1.27 1.27))))\n'
        ' (property "Value" "%s" (at 0 %s 0) (effects (font (size 1.27 1.27))))\n'
        ' (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))\n'
        ' (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))\n'
        ' (property "Description" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))\n'
        ' (symbol "%s_0_1" (rectangle (start %s %s) (end %s %s) (stroke (width 0.254) (type default)) (fill (type background))))\n'
        ' (symbol "%s_1_1" %s)\n)'
    ) % (lib, name, ref, fmt(y1 + 1.27), esc(name), fmt(y0 - 1.27), name, fmt(x0), fmt(y1), fmt(x1), fmt(y0), name,
         "\n  ".join(pins_txt))
    return Sym("%s:%s" % (lib, name), text, pins, (x0 - pl, y0 - (pl if bottom else 0), x1 + pl, y1 + (pl if top else 0)))

def fmt(v):
    s = ("%.4f" % v).rstrip('0').rstrip('.')
    return "0" if s in ("-0", "") else s

# ---------------------------------------------------------------------------------------
# Parts
# ---------------------------------------------------------------------------------------
class Part:
    def __init__(self, ref, sym, value, footprint, pins, sheet, mpn="", mfr="", cost=0.0, desc="",
                 place=None, dnp=False, note="", single_source=False, height=None):
        self.ref, self.sym, self.value, self.footprint = ref, sym, value, footprint
        self.pins = pins          # dict num -> net (None = no-connect)
        self.sheet, self.mpn, self.mfr, self.cost, self.desc = sheet, mpn, mfr, cost, desc
        self.place, self.dnp, self.note, self.single_source = place, dnp, note, single_source
        self.uuid = uid()
        self.height = height

# ---------------------------------------------------------------------------------------
# Schematic writer
# ---------------------------------------------------------------------------------------
PAPERS = [("A4", 297.0, 210.0), ("A3", 420.0, 297.0), ("A2", 594.0, 420.0), ("A1", 841.0, 594.0), ("A0", 1189.0, 841.0)]

def _label_len(net):
    return len(net) * 1.05 + 3.0

class Board:
    def __init__(self, name, title, rev, outdir, company="Aumio Sarker", comments=()):
        self.name, self.title, self.rev, self.outdir = name, title, rev, outdir
        self.company, self.comments = company, comments
        self.parts = []
        self.sheets = []          # list of (key, title, notes)
        self.syms = {}
        self.root_uuid = uid()
        self.sheet_uuids = {}
        self.pcb = {}             # outline etc. consumed by pcbgen

    def sheet(self, key, title, notes=""):
        self.sheets.append((key, title, notes))
        self.sheet_uuids[key] = uid()

    def add(self, p):
        if isinstance(p.sym, Sym):
            self.syms[p.sym.lib_id] = p.sym
        else:
            lib, nm = p.sym.split(":")
            if p.sym not in self.syms:
                self.syms[p.sym] = lib_symbol(lib, nm)
        if p.sheet not in self.sheet_uuids:
            raise KeyError("unknown sheet " + p.sheet)
        sym = self.syms[p.sym if isinstance(p.sym, str) else p.sym.lib_id]
        for num in p.pins:
            if num not in sym.pins:
                raise KeyError("%s: pin %s not in symbol %s (has %s)" % (p.ref, num, sym.lib_id, list(sym.pins)))
        for num, pd in sym.pins.items():
            if num not in p.pins:
                raise KeyError("%s: symbol pin %s (%s) unassigned" % (p.ref, num, pd['name']))
        self.parts.append(p)
        return p

    def symfor(self, p):
        return self.syms[p.sym if isinstance(p.sym, str) else p.sym.lib_id]

    # -----------------------------------------------------------------------------------
    def nets(self):
        nets = {}
        for p in self.parts:
            for num, net in p.pins.items():
                if net:
                    nets.setdefault(net, []).append((p.ref, num, p.sheet))
        return nets

    def write(self):
        os.makedirs(self.outdir, exist_ok=True)
        nets = self.nets()
        net_sheets = {n: set(s for _, _, s in v) for n, v in nets.items()}
        globals_ = {n for n, s in net_sheets.items() if len(s) > 1}
        page_no = {}
        for i, (key, title, notes) in enumerate(self.sheets):
            page_no[key] = i + 2
            self._write_sheet(key, title, notes, globals_, page_no[key])
        self._write_root(page_no)
        self._write_project()
        self._write_symlib()
        self._write_netlist_json(nets)
        return globals_

    # -----------------------------------------------------------------------------------
    def _title_block(self, sheet_title):
        c = "".join('(comment %d "%s")' % (i + 1, esc(t)) for i, t in enumerate(self.comments[:4]))
        return '(title_block (title "%s") (date "%s") (rev "%s") (company "%s") %s)' % (
            esc(self.title + " - " + sheet_title), datetime.date.today().isoformat(), self.rev, esc(self.company), c)

    def _write_sheet(self, key, title, notes, globals_, page):
        parts = [p for p in self.parts if p.sheet == key]
        items = []
        used_syms = {}
        # ---- layout: rows of cells
        cells = []
        for p in parts:
            s = self.symfor(p)
            used_syms[s.lib_id] = s
            x0, y0, x1, y1 = s.bbox
            lmax = {0: 0, 180: 0, 90: 0, 270: 0}
            for num, pd in s.pins.items():
                net = p.pins.get(num)
                L = _label_len(net) if net else 2
                a = int(pd['ang']) % 360
                lmax[a] = max(lmax[a], L)
            left = -x0 + GRID + lmax[0]
            right = x1 + GRID + lmax[180]
            top = y1 + GRID + lmax[270] + 3.0      # lib y up; pins pointing down (270) are on top
            bot = -y0 + GRID + lmax[90] + 3.0
            cells.append((p, s, left, right, top, bot))
        # order: functional clusters (anchor IC followed by its passives), biggest cluster first
        groups = (self.pcb or {}).get("groups", {})
        anchor_of = {}
        for a, members in groups.items():
            anchor_of[a] = a
            for m in members:
                anchor_of[m] = a
        def ckey(c):
            p = c[0]
            a = anchor_of.get(p.ref)
            if a is None:
                return (1, "zz", 1, p.ref)
            return (0, a, 0 if p.ref == a else 1, p.ref)
        cells.sort(key=ckey)
        for c in cells:
            c[0]._cluster = anchor_of.get(c[0].ref, "zz_" + c[0].ref[:1])
        for paper, PW, PH in PAPERS:
            ok, placed = self._pack(cells, PW, PH)
            if ok:
                break
        for (p, s, X, Y) in placed:
            items.append(self._symbol_instance(p, s, X, Y, key))
            items.extend(self._pin_connections(p, s, X, Y, globals_))
        # notes text
        if notes:
            items.append('(text "%s" (exclude_from_sim no) (at 15 %s 0) (effects (font (size 1.6 1.6)) (justify left top)) (uuid "%s"))'
                         % (esc(notes), fmt(PH - 60), uid()))
        libs = "\n".join(s.text for s in used_syms.values())
        txt = ('(kicad_sch (version %s) (generator "eeschema") (generator_version "10.0") (uuid "%s") (paper "%s")\n%s\n'
               '(lib_symbols\n%s\n)\n%s\n(embedded_fonts no)\n)\n') % (
            SCH_VERSION, uid(), paper, self._title_block(title), libs, "\n".join(items))
        open(os.path.join(self.outdir, "%s_%s.kicad_sch" % (self.name, key)), "w", encoding="utf8").write(txt)

    def _pack(self, cells, PW, PH):
        mx, my = 15.0, 15.0
        x, y, rowh = mx, my, 0.0
        placed = []
        last = None
        for (p, s, l, r, t, b) in cells:
            w, h = l + r, t + b
            newcluster = last is not None and p._cluster != last and (p._cluster in (self.pcb or {}).get("groups", {}))
            last = p._cluster
            if x + w > PW - mx or (newcluster and x > mx):
                x = mx
                y += rowh
                rowh = 0
            if y + h > PH - 75:      # leave space for title block + notes
                return False, []
            X = snap(x + l, GRID)
            Y = snap(y + t, GRID)
            placed.append((p, s, X, Y))
            x += w + 2.54
            rowh = max(rowh, h + 2.54)
        return True, placed

    def _symbol_instance(self, p, s, X, Y, key):
        x0, y0, x1, y1 = s.bbox
        props = [("Reference", p.ref, X, Y - y1 - 1.6, False),
                 ("Value", p.value, X, Y - y0 + 1.6, False),
                 ("Footprint", p.footprint, X, Y, True),
                 ("Datasheet", "", X, Y, True),
                 ("Description", p.desc, X, Y, True),
                 ("MPN", p.mpn, X, Y, True),
                 ("Manufacturer", p.mfr, X, Y, True),
                 ("Cost_USD_1k", "%.4f" % p.cost, X, Y, True)]
        ptxt = "".join('(property "%s" "%s" (at %s %s 0) (effects (font (size 1.27 1.27))%s))'
                       % (k, esc(v), fmt(px), fmt(py), " (hide yes)" if hide else "") for k, v, px, py, hide in props)
        pins = "".join('(pin "%s" (uuid "%s"))' % (esc(n), uid()) for n in s.pins)
        path = "/%s/%s" % (self.root_uuid, self.sheet_uuids[key])
        return ('(symbol (lib_id "%s") (at %s %s 0) (unit 1) (body_style 1) (exclude_from_sim no) (in_bom yes) (on_board yes) '
                '(in_pos_files yes) (dnp %s) (uuid "%s") %s %s (instances (project "%s" (path "%s" (reference "%s") (unit 1)))))'
                % (s.lib_id, fmt(X), fmt(Y), "yes" if p.dnp else "no", p.uuid, ptxt, pins, self.name, path, p.ref))

    def _pin_connections(self, p, s, X, Y, globals_):
        out = []
        done = set()
        for num, pd in s.pins.items():
            net = p.pins.get(num)
            px, py = X + pd['x'], Y - pd['y']
            key = (round(px, 3), round(py, 3))
            a = int(pd['ang']) % 360
            ox, oy = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[a]
            if net is None:
                if key not in done:
                    out.append('(no_connect (at %s %s) (uuid "%s"))' % (fmt(px), fmt(py), uid()))
                done.add(key)
                continue
            if key in done:
                continue
            done.add(key)
            ex, ey = px + ox * GRID, py + oy * GRID
            out.append('(wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid "%s"))'
                       % (fmt(px), fmt(py), fmt(ex), fmt(ey), uid()))
            ang, just = {(-1, 0): (180, "right"), (1, 0): (0, "left"), (0, -1): (90, "left"), (0, 1): (270, "right")}[(ox, oy)]
            if net in globals_:
                out.append('(global_label "%s" (shape bidirectional) (at %s %s %d) (fields_autoplaced yes) '
                           '(effects (font (size 1.27 1.27)) (justify %s)) (uuid "%s") '
                           '(property "Intersheetrefs" "${INTERSHEET_REFS}" (at %s %s 0) (effects (font (size 1.27 1.27)) (hide yes))))'
                           % (esc(net), fmt(ex), fmt(ey), ang, just, uid(), fmt(ex), fmt(ey)))
            else:
                out.append('(label "%s" (at %s %s %d) (fields_autoplaced yes) (effects (font (size 1.27 1.27)) (justify %s bottom)) (uuid "%s"))'
                           % (esc(net), fmt(ex), fmt(ey), ang, just, uid()))
        return out

    def _write_root(self, page_no):
        items = []
        x, y = 25.4, 40.64
        for i, (key, title, notes) in enumerate(self.sheets):
            su = self.sheet_uuids[key]
            fn = "%s_%s.kicad_sch" % (self.name, key)
            w, h = 76.2, 30.48
            items.append(
                '(sheet (at %s %s) (size %s %s) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) '
                '(stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0)) (uuid "%s") '
                '(property "Sheetname" "%s" (at %s %s 0) (effects (font (size 1.524 1.524)) (justify left bottom))) '
                '(property "Sheetfile" "%s" (at %s %s 0) (effects (font (size 1.27 1.27)) (justify left top))) '
                '(instances (project "%s" (path "/%s" (page "%d")))))'
                % (fmt(x), fmt(y), fmt(w), fmt(h), su, esc(title), fmt(x), fmt(y - 0.8), fn, fmt(x), fmt(y + h + 0.8),
                   self.name, self.root_uuid, page_no[key]))
            items.append('(text "%s" (exclude_from_sim no) (at %s %s 0) (effects (font (size 1.27 1.27)) (justify left top)) (uuid "%s"))'
                         % (esc(notes[:600]), fmt(x + 2), fmt(y + 3), uid()))
            x += 95.25
            if x > 330:
                x = 25.4
                y += 55.88
        if self.pcb.get("root_notes"):
            items.append('(text "%s" (exclude_from_sim no) (at 25.4 %s 0) (effects (font (size 1.6 1.6)) (justify left top)) (uuid "%s"))'
                         % (esc(self.pcb["root_notes"]), fmt(y + 50), uid()))
        txt = ('(kicad_sch (version %s) (generator "eeschema") (generator_version "10.0") (uuid "%s") (paper "A3")\n%s\n'
               '(lib_symbols)\n%s\n(sheet_instances (path "/" (page "1")))\n(embedded_fonts no)\n)\n') % (
            SCH_VERSION, self.root_uuid, self._title_block("Top level"), "\n".join(items))
        open(os.path.join(self.outdir, "%s.kicad_sch" % self.name), "w", encoding="utf8").write(txt)

    def _write_project(self):
        pro = {
            "board": {"design_settings": {}},
            "meta": {"filename": "%s.kicad_pro" % self.name, "version": 3},
            "sheets": [[self.root_uuid, "Root"]] + [[self.sheet_uuids[k], t] for k, t, _ in self.sheets],
            "text_variables": {},
        }
        open(os.path.join(self.outdir, "%s.kicad_pro" % self.name), "w").write(json.dumps(pro, indent=2))
        open(os.path.join(self.outdir, "sym-lib-table"), "w").write(
            '(sym_lib_table (version 7)\n  (lib (name "IMUStrap")(type "KiCad")(uri "${KIPRJMOD}/../lib/IMUStrap.kicad_sym")(options "")(descr "Project custom symbols"))\n)\n')
        open(os.path.join(self.outdir, "fp-lib-table"), "w").write(
            '(fp_lib_table (version 7)\n  (lib (name "IMUStrap")(type "KiCad")(uri "${KIPRJMOD}/../lib/IMUStrap.pretty")(options "")(descr "Project custom footprints"))\n)\n')

    def _write_symlib(self):
        libdir = os.path.join(os.path.dirname(self.outdir), "lib")
        os.makedirs(libdir, exist_ok=True)
        path = os.path.join(libdir, "IMUStrap.kicad_sym")
        existing = {}
        if os.path.exists(path):
            t = open(path, encoding="utf8").read()
            for m in re.finditer(r'\n\(symbol "([^"]+)"', t):
                existing[m.group(1)] = block_at(t, m.start() + 1)
        for lid, s in self.syms.items():
            if lid.startswith("IMUStrap:"):
                nm = lid.split(":", 1)[1]
                existing[nm] = s.text.replace('(symbol "IMUStrap:%s"' % nm, '(symbol "%s"' % nm, 1)
        txt = '(kicad_symbol_lib (version 20251024) (generator "kigen") (generator_version "10.0")\n' + \
              "\n".join(existing[k] for k in sorted(existing)) + "\n)\n"
        open(path, "w", encoding="utf8").write(txt)

    def _write_netlist_json(self, nets):
        data = dict(board=self.name, title=self.title, rev=self.rev, root_uuid=self.root_uuid, pcb=self.pcb,
                    parts=[dict(ref=p.ref, value=p.value, footprint=p.footprint, pins=p.pins, sheet=p.sheet,
                                sheet_uuid=self.sheet_uuids[p.sheet], uuid=p.uuid, mpn=p.mpn, mfr=p.mfr, cost=p.cost,
                                desc=p.desc, place=p.place, dnp=p.dnp, note=p.note, single_source=p.single_source)
                           for p in self.parts],
                    nets=sorted(nets))
        open(os.path.join(self.outdir, "%s.netlist.json" % self.name), "w").write(json.dumps(data, indent=1))
