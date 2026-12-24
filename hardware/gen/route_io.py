"""KiCad python: Specctra DSN export / SES import for autorouting with Freerouting.
usage:  python route_io.py export <board.kicad_pcb> <out.dsn>
        python route_io.py import <board.kicad_pcb> <in.ses>   (imports tracks/vias, refills zones, saves)"""
import sys, pcbnew

def main():
    mode, pcb, f = sys.argv[1:4]
    b = pcbnew.LoadBoard(pcb)
    if mode == "fix":
        # split all-layer antenna keep-outs (as made by older pcbgen) into below-F.Cu no-copper + F.Cu feed-allowed
        n = 0
        for z in list(b.Zones()):
            if z.GetIsRuleArea() and z.GetDoNotAllowTracks() and z.GetLayerSet().Contains(pcbnew.F_Cu):
                ls = z.GetLayerSet(); ls.RemoveLayer(pcbnew.F_Cu); z.SetLayerSet(ls)
                zf = pcbnew.ZONE(b); zf.SetIsRuleArea(True)
                zf.SetDoNotAllowTracks(False); zf.SetDoNotAllowVias(True); zf.SetDoNotAllowPads(False); zf.SetDoNotAllowZoneFills(True)
                zf.SetLayer(pcbnew.F_Cu)
                zf.Outline().Append(z.Outline()); b.Add(zf); n += 1
        # widen any track below the board minimum (Freerouting neck-downs)
        mn = b.GetDesignSettings().m_TrackMinWidth
        w = 0
        for t in b.GetTracks():
            if t.GetClass() == "PCB_TRACK" and t.GetWidth() < mn:
                t.SetWidth(mn); w += 1
        pcbnew.SaveBoard(pcb, b)
        print("keepouts split", n, "tracks widened", w)
        return
    if mode == "export":
        if b.GetCopperLayerCount() == 2:
            # 2-layer board: the B.Cu GND pour would block the second routing layer; it is re-poured after SES import
            for z in list(b.Zones()):
                if not z.GetIsRuleArea():
                    b.Remove(z)
        ok = pcbnew.ExportSpecctraDSN(b, f)
        print("export", ok)
    else:
        ok = pcbnew.ImportSpecctraSES(b, f)
        print("import", ok, "tracks", len(b.GetTracks()))
        filler = pcbnew.ZONE_FILLER(b)
        filler.Fill(b.Zones())
        pcbnew.SaveBoard(pcb, b)

if __name__ == "__main__":
    main()
