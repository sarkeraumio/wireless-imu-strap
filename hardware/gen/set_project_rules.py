"""Write design rules + netclasses (fab class per board) into each .kicad_pro. Run after boards.py/pcbgen.py, before routing."""
import json, os

HW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

def cls(name, clr, w, vd, vdr, prio):
    return {"bus_width": 12, "clearance": clr, "diff_pair_gap": 0.2, "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2,
            "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1, "name": name, "pcb_color": "rgba(0, 0, 0, 0.000)",
            "priority": prio, "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": w, "via_diameter": vd, "via_drill": vdr,
            "wire_width": 6}

FOUR = dict(rules=dict(min_clearance=0.1, min_track_width=0.1, min_via_diameter=0.4, min_via_annular_width=0.1,
                       min_through_hole_diameter=0.2, min_copper_edge_clearance=0.25, min_hole_clearance=0.19,
                       min_hole_to_hole=0.25, min_connection=0.0, solder_mask_to_copper_clearance=0.0),
            classes=[cls("Default", 0.1, 0.127, 0.4, 0.2, 2147483647), cls("Power", 0.1, 0.25, 0.45, 0.2, 0), cls("RF", 0.15, 0.25, 0.4, 0.2, 1)])
TWO = dict(rules=dict(min_clearance=0.15, min_track_width=0.15, min_via_diameter=0.6, min_via_annular_width=0.13,
                      min_through_hole_diameter=0.3, min_copper_edge_clearance=0.25, min_hole_clearance=0.19,
                      min_hole_to_hole=0.25, min_connection=0.0, solder_mask_to_copper_clearance=0.0),
           classes=[cls("Default", 0.15, 0.2, 0.6, 0.3, 2147483647), cls("Power", 0.2, 0.5, 0.8, 0.4, 0)])

PATTERNS = {
    "node": {"Power": ["VIN", "VBAT", "VSYS", "BUCK_SW", "DCC", "DCC_L", "GND", "+3V0"], "RF": ["RF_50", "RF_ANT", "RF_FEED"]},
    "dongle": {"Power": ["VBUS", "+3V3", "GND", "DCC", "DCCH", "DCC_L"],
               "RF": ["RF_50", "RF_ANT", "ANT_A_FEED", "ANT_A_M", "ANT_B_FEED", "ANT_B_M", "SW_A", "SW_B", "SW_IN"]},
    "dock": {"Power": ["+5V", "VBUS_C", "GND", "+3V3"] + ["S%d_5V" % i for i in range(1, 8)] + ["S%d_VBUS" % i for i in range(1, 8)]},
}

for b, spec in (("node", FOUR), ("dongle", FOUR), ("dock", TWO)):
    p = os.path.join(HW, b, b + ".kicad_pro")
    j = json.load(open(p))
    j.setdefault("board", {}).setdefault("design_settings", {})["rules"] = spec["rules"]
    pats = [{"netclass": c, "pattern": n} for c, nets in PATTERNS[b].items() for n in nets]
    j["net_settings"] = {"classes": spec["classes"], "meta": {"version": 4}, "net_colors": None,
                         "netclass_assignments": None, "netclass_patterns": pats}
    json.dump(j, open(p, "w"), indent=2)
    print(b, "ok", len(pats), "patterns")
