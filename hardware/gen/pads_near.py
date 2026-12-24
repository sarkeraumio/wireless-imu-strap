"""KiCad python: list pads and tracks in a window.  usage: pads_near.py board.kicad_pcb x0 y0 x1 y1"""
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
x0, y0, x1, y1 = map(float, sys.argv[2:6])
mm = pcbnew.ToMM
def inside(p):
    return x0 <= mm(p.x) <= x1 and y0 <= mm(p.y) <= y1
for fp in b.GetFootprints():
    for p in fp.Pads():
        if inside(p.GetPosition()):
            s = p.GetSize()
            print("PAD %s.%s net=%s @%.3f,%.3f size %.2fx%.2f rot %.0f layer %s" % (fp.GetReference(), p.GetNumber(), p.GetNetname(),
                  mm(p.GetPosition().x), mm(p.GetPosition().y), mm(s.x), mm(s.y), p.GetOrientationDegrees(), "F" if p.IsOnLayer(pcbnew.F_Cu) else "B"))
for t in b.GetTracks():
    if inside(t.GetStart()) or inside(t.GetEnd()):
        kind = "VIA " if t.GetClass() == "PCB_VIA" else "TRK "
        print("%s%s %s %.3f,%.3f -> %.3f,%.3f w %.3f" % (kind, t.GetNetname(), b.GetLayerName(t.GetLayer()), mm(t.GetStart().x), mm(t.GetStart().y),
              mm(t.GetEnd().x), mm(t.GetEnd().y), mm(t.GetWidth(pcbnew.F_Cu) if t.GetClass() == "PCB_VIA" else t.GetWidth())))

