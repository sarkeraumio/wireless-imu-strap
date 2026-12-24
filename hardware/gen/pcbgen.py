"""
pcbgen - builds <board>.kicad_pcb from <board>.netlist.json with KiCad's pcbnew API.
Run with KiCad's python:  "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" pcbgen.py node dongle dock

Places every footprint (explicit coordinates for ICs/RF/connectors, greedy packing of
each IC's passives around it), assigns nets to pads, draws the outline, antenna
keep-out, reference planes, and the cell / enclosure outlines (R3 evidence).
Routing is NOT done by this script (see design note, "Next steps").
"""
import sys, os, json, math
import pcbnew

HW = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FPROOT = r"C:\Program Files\KiCad\10.0\share\kicad\footprints"
MM = pcbnew.FromMM

def v(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))

def load_fp(spec):
    lib, name = spec.split(":", 1)
    path = os.path.join(HW, "lib", "IMUStrap.pretty") if lib == "IMUStrap" else os.path.join(FPROOT, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        raise RuntimeError("footprint not found " + spec)
    return fp

def seg(b, layer, x1, y1, x2, y2, w=0.1):
    s = pcbnew.PCB_SHAPE(b)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(v(x1, y1)); s.SetEnd(v(x2, y2))
    s.SetLayer(layer); s.SetWidth(MM(w))
    b.Add(s)

def arc(b, layer, sx, sy, mx, my, ex, ey, w=0.1):
    s = pcbnew.PCB_SHAPE(b)
    s.SetShape(pcbnew.SHAPE_T_ARC)
    s.SetArcGeometry(v(sx, sy), v(mx, my), v(ex, ey))
    s.SetLayer(layer); s.SetWidth(MM(w))
    b.Add(s)

def rrect(b, layer, x0, y0, x1, y1, r, w=0.1):
    if r <= 0:
        for a in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
            seg(b, layer, *a, w=w)
        return
    seg(b, layer, x0 + r, y0, x1 - r, y0, w); seg(b, layer, x1, y0 + r, x1, y1 - r, w)
    seg(b, layer, x1 - r, y1, x0 + r, y1, w); seg(b, layer, x0, y1 - r, x0, y0 + r, w)
    k = r * (1 - 1 / math.sqrt(2))
    arc(b, layer, x1 - r, y0, x1 - k, y0 + k, x1, y0 + r, w)
    arc(b, layer, x1, y1 - r, x1 - k, y1 - k, x1 - r, y1, w)
    arc(b, layer, x0 + r, y1, x0 + k, y1 - k, x0, y1 - r, w)
    arc(b, layer, x0, y0 + r, x0 + k, y0 + k, x0 + r, y0, w)

def text(b, layer, s, x, y, size=1.0, mirror=False):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(s); t.SetPosition(v(x, y)); t.SetLayer(layer)
    t.SetTextSize(v(size, size)); t.SetTextThickness(MM(size * 0.15))
    if mirror:
        t.SetMirrored(True)
    b.Add(t)

def zone(b, layer_name, net, pts, rule=False):
    z = pcbnew.ZONE(b)
    if rule:
        # antenna keep-out: no copper at all below F.Cu; on F.Cu no pour/vias but the antenna feed track may enter
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(False)
        z.SetDoNotAllowZoneFills(True)
        ls = pcbnew.LSET.AllCuMask()
        ls.RemoveLayer(pcbnew.F_Cu)
        z.SetLayerSet(ls)
        zf = pcbnew.ZONE(b)
        zf.SetIsRuleArea(True)
        zf.SetDoNotAllowTracks(False); zf.SetDoNotAllowVias(True); zf.SetDoNotAllowPads(False); zf.SetDoNotAllowZoneFills(True)
        zf.SetLayer(pcbnew.F_Cu)
        olf = zf.Outline(); olf.NewOutline()
        for x, y in pts:
            olf.Append(MM(x), MM(y))
        b.Add(zf)
    else:
        z.SetLayer(b.GetLayerID(layer_name))
        z.SetNet(net)
        z.SetMinThickness(MM(0.15))
        z.SetLocalClearance(MM(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        try:
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        except Exception:
            pass
    ol = z.Outline()
    ol.NewOutline()
    for x, y in pts:
        ol.Append(MM(x), MM(y))
    b.Add(z)
    return z

def flip(fp):
    try:
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    except Exception:
        fp.Flip(fp.GetPosition(), False)

def bbox_mm(fp):
    try:
        bb = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd).BBox()
        if bb.GetWidth() > 0:
            return (pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))
    except Exception:
        pass
    bb = fp.GetBoundingBox(False)
    return (pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))

def overlap(a, b, c=0.05):
    return not (a[2] + c <= b[0] or b[2] + c <= a[0] or a[3] + c <= b[1] or b[3] + c <= a[1])

def build(name):
    d = os.path.join(HW, name)
    data = json.load(open(os.path.join(d, name + ".netlist.json")))
    pcb = data["pcb"]
    W, H, OX, OY = pcb["w"], pcb["h"], 100.0, 100.0
    path = os.path.join(d, name + ".kicad_pcb")
    b = pcbnew.NewBoard(path)
    b.SetCopperLayerCount(pcb["layers"])
    ds = b.GetDesignSettings()
    ds.SetBoardThickness(MM(pcb["thickness"]))
    four = pcb["layers"] >= 4
    ds.m_TrackMinWidth = MM(0.1 if four else 0.15)
    ds.m_MinClearance = MM(0.1 if four else 0.15)
    ds.m_ViasMinSize = MM(0.4 if four else 0.6)
    ds.m_MinThroughDrill = MM(0.2 if four else 0.3)
    ds.m_CopperEdgeClearance = MM(0.25)
    ds.m_HoleToHoleMin = MM(0.25)
    try:
        ds.m_HoleClearance = MM(0.19)     # GCT USB4105 land pattern has 0.194 mm NPTH-to-pad; JLCPCB hole-to-copper min 0.15-0.2 mm
    except Exception:
        pass
    try:
        nc = ds.m_NetSettings.GetDefaultNetclass()
        nc.SetClearance(MM(0.1 if four else 0.15)); nc.SetTrackWidth(MM(0.12 if four else 0.2))
        nc.SetViaDiameter(MM(0.4 if four else 0.6)); nc.SetViaDrill(MM(0.2 if four else 0.3))
    except Exception as e:
        print("netclass:", e)

    nets = {}
    for n in data["nets"]:
        ni = pcbnew.NETINFO_ITEM(b, n)
        b.Add(ni)
        nets[n] = ni

    # outline
    rrect(b, pcbnew.Edge_Cuts, OX, OY, OX + W, OY + H, pcb["r"], 0.1)
    occupied = {"F": [], "B": []}
    keep = [(OX + a, OY + c, OX + bb, OY + dd) for a, c, bb, dd in pcb.get("keepouts", [])]

    fps = {}
    place = pcb.get("place", {})
    groups = pcb.get("groups", {})
    anchor_of = {m: a for a, ms in groups.items() for m in ms}
    parts = [p for p in data["parts"] if p["footprint"] and not (p.get("place") or {}).get("virtual")]
    for p in parts:
        fp = load_fp(p["footprint"])
        fp.SetReference(p["ref"]); fp.SetValue(p["value"])
        try:
            fp.SetPath(pcbnew.KIID_PATH("/%s/%s" % (p["sheet_uuid"], p["uuid"])))
        except Exception:
            pass
        for k in ("MPN", "Manufacturer"):
            try:
                fp.SetField(k, p["mpn"] if k == "MPN" else p["mfr"])
                fld = fp.GetField(k)
                fld.SetVisible(False)
                fld.SetLayer(pcbnew.F_Fab)
                fld.SetPosition(fp.GetPosition())
            except Exception as e:
                print("field", e)
        if p.get("dnp"):
            try:
                fp.SetDNP(True)
            except Exception:
                pass
        for pad in fp.Pads():
            num = pad.GetNumber()
            if num in p["pins"] and p["pins"][num]:
                pad.SetNet(nets[p["pins"][num]])
        # dense board: reference designators go to the fab layer (assembly drawing), not silkscreen
        fp.Reference().SetLayer(pcbnew.F_Fab)
        fp.Reference().SetTextSize(v(0.4, 0.4)); fp.Reference().SetTextThickness(MM(0.06))
        try:
            if fp.GetPadCount() > 6:
                fp.SetAllowSolderMaskBridges(True)    # fine-pitch QFN/LGA/BGA: mask web per fab capability
        except Exception:
            pass
        b.Add(fp)
        fps[p["ref"]] = (fp, p)

    def put(fp, x, y, rot, side):
        fp.SetPosition(v(OX + x, OY + y))
        fp.SetOrientationDegrees(rot)
        if side == "B" and not fp.IsFlipped():
            flip(fp)

    # explicit placements
    for ref, (x, y, rot, side) in place.items():
        if ref in fps:
            fp = fps[ref][0]
            put(fp, x, y, rot, side)
            occupied[side].append(bbox_mm(fp))

    def fits(bb, side):
        if bb[0] < OX + 0.3 or bb[1] < OY + 0.3 or bb[2] > OX + W - 0.3 or bb[3] > OY + H - 0.3:
            return False
        if any(overlap(bb, k, 0.0) for k in keep):
            return False
        return not any(overlap(bb, o) for o in occupied[side])

    def pack(fp, ax, ay, side, rot=0):
        put(fp, ax, ay, rot, side)
        for r in [i * 0.25 for i in range(0, 400)]:
            n = max(1, int(2 * math.pi * r / 0.25))
            for k in range(n):
                th = 2 * math.pi * k / n
                for rr in ((0, 90) if fp.GetPadCount() == 2 else (0,)):
                    x, y = ax + r * math.cos(th), ay + r * math.sin(th)
                    put(fp, x, y, rr, side)
                    bb = bbox_mm(fp)
                    if fits(bb, side):
                        occupied[side].append(bb)
                        return True
        return False

    unplaced = []
    # grouped passives near their anchor
    for anchor, members in groups.items():
        if anchor not in fps:
            continue
        afp = fps[anchor][0]
        ax, ay = pcbnew.ToMM(afp.GetPosition().x) - OX, pcbnew.ToMM(afp.GetPosition().y) - OY
        side = "B" if afp.IsFlipped() else "F"
        for m in members:
            if m in fps and m not in place:
                if not pack(fps[m][0], ax, ay, side):
                    unplaced.append(m)
    # everything else
    for ref, (fp, p) in fps.items():
        if ref in place or ref in anchor_of:
            continue
        side = (p.get("place") or {}).get("side", "F")
        if ref.startswith("TP") and pcb.get("bottom_tp"):
            side = "B"
        if not pack(fp, W / 2, H / 2, side):
            unplaced.append(ref)

    # planes + keepouts
    e, c = 0.35, pcb["r"] * 0.7 + 0.5
    pts = [(OX + c, OY + e), (OX + W - c, OY + e), (OX + W - e, OY + c), (OX + W - e, OY + H - c),
           (OX + W - c, OY + H - e), (OX + c, OY + H - e), (OX + e, OY + H - c), (OX + e, OY + c)]
    x0p = pcb.get("plane_x0")
    if x0p:
        pts = [(OX + x0p, OY + e), (OX + W - c, OY + e), (OX + W - e, OY + c), (OX + W - e, OY + H - c),
               (OX + W - c, OY + H - e), (OX + x0p, OY + H - e)]
    for layer, net in pcb.get("planes", []):
        if net in nets:
            zone(b, layer, nets[net], pts)
    for k in keep:
        zone(b, None, None, [(k[0], k[1]), (k[2], k[1]), (k[2], k[3]), (k[0], k[3])], rule=True)
        text(b, pcbnew.Cmts_User, "ANTENNA KEEP-OUT (all Cu)", k[0] + 0.3, k[3] - 0.6, 0.5)

    # mechanical outlines
    for nm, rect, side, label in pcb.get("outlines", []):
        if rect:
            x0, y0, x1, y1 = rect
            layer = pcbnew.User_1 if nm != "enclosure" and nm != "case" else pcbnew.User_2
            rrect(b, layer, OX + x0, OY + y0, OX + x1, OY + y1, 1.0 if nm in ("enclosure", "case") else 0.5, 0.1)
            text(b, layer, label, OX + x0 + 0.5, OY + (y1 if nm == "cell" else y0) + (-0.8 if nm == "cell" else -0.6), 0.6)
        else:
            text(b, pcbnew.User_2, label, OX + 2, OY + H + 3, 1.2)
    text(b, pcbnew.B_SilkS, "STRAP %s rev %s" % (name.upper(), data["rev"]), OX + W / 2 + 4, OY + 1.6, 0.8 if W < 30 else 1.2, mirror=True)
    text(b, pcbnew.Cmts_User, "Fab: " + pcb["fabclass"], OX, OY - 2.5, 0.6)
    try:
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    except Exception as e:
        print("fill:", e)
    b.Save(path)
    print(name, "footprints:", len(fps), "unplaced:", unplaced)
    return unplaced

if __name__ == "__main__":
    for n in sys.argv[1:] or ["node", "dongle", "dock"]:
        build(n)
