# Wireless IMU Strap

![Node enclosure](mechanical/node_iso.png)

A design study for a body-worn motion-capture system. By [Aumio Sarker](https://sarkeraumio.github.io).

This repository holds the system design for 7 wireless BNO085 nodes, a USB receiver dongle, and a 7-slot USB-C charging and upload dock.

**Start here:** [docs/System_Design_Note.pdf](docs/System_Design_Note.pdf). It has 6 pages of main body plus appendices A to D: budgets, compliance matrix, verification plan and assumptions.

## What is in this repository

| # | Item | Files |
|---|---|---|
| 1 | System design note | `docs/System_Design_Note.pdf` (+ `.html`). Budgets are computed by `analysis/budgets.py`, which writes `analysis/budgets_out.md` and `.json`. |
| 2 | Compliance matrix R1–R20, O1–O3 | `docs/Compliance_Matrix.pdf` and `.xlsx` (also Appendix B) |
| 3 | Schematics | `hardware/<board>/<board>.kicad_sch` (hierarchical) and `hardware/<board>/out/<board>-schematic.pdf`. ERC reports show 0 violations. |
| 4 | PCB designs | `hardware/<board>/<board>.kicad_pcb`, plus in `out/`: `-layers.pdf`, `gerbers/`, `-cpl.csv`, `.step`, `-render-*.png` and `-drc.rpt` / `-drc.json` |
| 5 | BOM | `bom/node_BOM.csv`, `bom/dongle_BOM.csv`, `bom/dock_BOM.csv` and `bom/IMUStrap_BOM.xlsx` (single-source parts highlighted) |
| 6 | Verification plan | `docs/Verification_Plan.pdf` (also Appendix C) |
| – | Node enclosure (R3/O1) | `mechanical/node_assembly.f3d` and `.step`, plus renders `node_*.png` and `node_mass.json` |

`<board>` is one of `node`, `dongle` or `dock`.

## Key numbers

These are calculated or simulated design values, not measurements. No hardware has been built yet.

| Item | Result |
|---|---|
| Node size | 27.6 × 22.6 × 8.3 mm (5.1 cm³) |
| Node mass | 6.5 g |
| Latency | p95 8.7 ms, p99.9 17.7 ms |
| Live loss | < 0.0003 % |
| Sync between any node pair | 149 µs p99 |
| Runtime | 8.2 h (6.6 h at end of life) |
| Charge time | 0–80 % in 61 min |
| Surface temperature | 37.1 °C |
| Upload | 7 × 2 h logs in about 48 s over USB |
| Node BOM | USD 22.60 at 1k units |
| Weakest point | RF margin under worst-case torso shadow: 2.8 dB at 2 Mbps. The costed fix is a front-end module (FEM) on the dongle. |

## Status and what is not finished

- **PCB routing is not finished.** All three boards are placed on their final outlines, with the stack-up, planes, keep-outs and RF matching layout. ERC shows 0 errors on all three.

  | Board | Connections left to route | DRC errors |
  |---|---|---|
  | Node | 23 | 1 (clearance) |
  | Dongle | 6 | 2 (clearance) |
  | Dock | 310 (placed, not routed) | 0 |

- **Values marked EST** in the documents are estimates. Each one has a measurement in the verification plan.
- **Firmware is specified but not written:** TDMA, timebase regression, logging, USB CDC upload and the host merge.

## Regenerating everything

```powershell
# schematics, PCB placement, netlists (KiCad 10)
cd hardware\gen
# Warning: pcbgen.py rewrites the .kicad_pcb files from scratch and erases the routing.
python boards.py                                            # writes .kicad_sch / .kicad_pro / netlist.json
& "C:\Program Files\KiCad\10.0\bin\python.exe" pcbgen.py    # writes .kicad_pcb (placement, planes, outlines, rules)
.\export_all.ps1                                            # ERC, DRC, PDFs, Gerbers, drill, CPL, STEP, renders
python make_bom.py                                          # bom/*.csv, bom/IMUStrap_BOM.xlsx
# budgets and documents
python ..\..\analysis\budgets.py
python ..\..\docs\make_docs.py                              # HTML + PDF (Edge headless) + Compliance xlsx
```

The node enclosure is built by `mechanical/build_node_enclosure.py`, a Fusion 360 API script. It was run through the Fusion MCP server using `mechanical/fusion_mcp.py`. You can also run it from Fusion's Scripts and Add-ins.

## Fabrication classes

| Board | Fab class |
|---|---|
| Node | JLCPCB 4-layer, 0.8 mm thick, ENIG. 0.1/0.1 mm track/space, 0.2/0.4 mm vias. Single-sided assembly. |
| Dongle | JLCPCB 4-layer, 1.0 mm thick, ENIG. Epoxy-filled via-in-pad for the aQFN73. |
| Dock | JLCPCB 2-layer, 1.6 mm thick, HASL. Standard rules. |
