"""
Fusion 360 script (run through the Fusion MCP server or Scripts & Add-ins):
builds the IMU node mechanical model around the KiCad STEP of the node PCB.

Stack (bottom = skin side):  base wall 0.8 | gap 0.2 | LiPo 4.0 | foam 0.2 | PCB 0.8 | parts <=1.1 | gap 0.2 | lid 0.8
Plan: PCB/cell 25.0 x 20.0 mm, 0.3 mm clearance, 1.0 mm wall -> 27.6 x 22.6 mm.
Outputs (next to this file): node_assembly.f3d, node_assembly.step, node_iso.png, node_top.png, node_section.png, node_mass.json
"""
import adsk.core, adsk.fusion, os, json, math

HERE = r"C:\path\to\wireless-imu-strap\mechanical"
STEP = r"C:\path\to\wireless-imu-strap\hardware\node\out\node.step"
CM = 0.1   # mm -> cm (Fusion API unit)

def P(x, y, z=0.0):
    return adsk.core.Point3D.create(x * CM, y * CM, z * CM)

def box(comp, x0, y0, x1, y1, z0, z1, name, op=adsk.fusion.FeatureOperations.NewBodyFeatureOperation, target=None):
    sk = comp.sketches.add(comp.xYConstructionPlane)
    sk.sketchCurves.sketchLines.addTwoPointRectangle(P(x0, y0), P(x1, y1))
    prof = sk.profiles.item(0)
    ext = comp.features.extrudeFeatures
    inp = ext.createInput(prof, op)
    inp.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(adsk.core.ValueInput.createByReal((z1 - z0) * CM)),
                         adsk.fusion.ExtentDirections.PositiveExtentDirection)
    inp.startExtent = adsk.fusion.OffsetStartDefinition.create(adsk.core.ValueInput.createByReal(z0 * CM))
    if target is not None:
        inp.participantBodies = [target]
    f = ext.add(inp)
    if op == adsk.fusion.FeatureOperations.NewBodyFeatureOperation:
        f.bodies.item(0).name = name
        return f.bodies.item(0)
    return f

def cyl_cut(comp, target, x, y, d, z0, z1):
    sk = comp.sketches.add(comp.xYConstructionPlane)
    sk.sketchCurves.sketchCircles.addByCenterRadius(P(x, y), d / 2 * CM)
    prof = sk.profiles.item(0)
    ext = comp.features.extrudeFeatures
    inp = ext.createInput(prof, adsk.fusion.FeatureOperations.CutFeatureOperation)
    inp.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(adsk.core.ValueInput.createByReal((z1 - z0) * CM)),
                         adsk.fusion.ExtentDirections.PositiveExtentDirection)
    inp.startExtent = adsk.fusion.OffsetStartDefinition.create(adsk.core.ValueInput.createByReal(z0 * CM))
    inp.participantBodies = [target]
    ext.add(inp)

def fillet_edges(comp, body, pred, r):
    coll = adsk.core.ObjectCollection.create()
    for e in body.edges:
        if pred(e):
            coll.add(e)
    if coll.count:
        fi = comp.features.filletFeatures.createInput()
        fi.addConstantRadiusEdgeSet(coll, adsk.core.ValueInput.createByReal(r * CM), True)
        comp.features.filletFeatures.add(fi)

def vertical(e):
    g = e.geometry
    if not isinstance(g, adsk.core.Line3D):
        return False
    s, t = g.startPoint, g.endPoint
    return abs(s.x - t.x) < 1e-6 and abs(s.y - t.y) < 1e-6

def run(_context: str):
    app = adsk.core.Application.get()
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    doc.name = "IMU node - enclosure"
    design = adsk.fusion.Design.cast(app.activeProduct)
    design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    root = design.rootComponent

    # ---------------------------------------------------------------- PCB from KiCad
    im = app.importManager
    opts = im.createSTEPImportOptions(STEP)
    im.importToTarget(opts, root)
    pcb_occ = root.occurrences.item(root.occurrences.count - 1)
    pcb_occ.component.name = "node_pcba (KiCad STEP)"
    # find the bare board body: largest planar body ~0.8 mm thick
    board = None
    for b in pcb_occ.component.bRepBodies:
        bb = b.boundingBox
        dx, dy, dz = (bb.maxPoint.x - bb.minPoint.x) / CM, (bb.maxPoint.y - bb.minPoint.y) / CM, (bb.maxPoint.z - bb.minPoint.z) / CM
        if 24 < dx < 26 and 19 < dy < 21 and dz < 1.0:
            board = b
    allb = pcb_occ.boundingBox
    if board is None:
        # search nested occurrences
        for o in pcb_occ.component.allOccurrences:
            for b in o.bRepBodies:
                bb = b.boundingBox
                dx, dy, dz = (bb.maxPoint.x - bb.minPoint.x) / CM, (bb.maxPoint.y - bb.minPoint.y) / CM, (bb.maxPoint.z - bb.minPoint.z) / CM
                if 24 < dx < 26 and 19 < dy < 21 and dz < 1.0:
                    board = b
    bb = board.boundingBox
    bx0, by0, bz0 = bb.minPoint.x / CM, bb.minPoint.y / CM, bb.minPoint.z / CM
    bx1, by1, bz1 = bb.maxPoint.x / CM, bb.maxPoint.y / CM, bb.maxPoint.z / CM
    ztop_parts = allb.maxPoint.z / CM
    print("board bbox mm", round(bx0, 2), round(by0, 2), round(bz0, 2), round(bx1, 2), round(by1, 2), round(bz1, 2), "parts top", round(ztop_parts, 2))

    # ---------------------------------------------------------------- mechanical component
    mocc = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    mc = mocc.component
    mc.name = "node_mechanics"
    clr, wall = 0.3, 1.0
    z_cell1 = bz0 - 0.2
    z_cell0 = z_cell1 - 4.0
    cell = box(mc, bx0, by0, bx1, by1, z_cell0, z_cell1, "LiPo LP402025 (4.0x20x25)")
    z_bot = z_cell0 - 0.2 - 0.8
    z_top = ztop_parts + 0.2 + 0.8
    ox0, oy0, ox1, oy1 = bx0 - clr - wall, by0 - clr - wall, bx1 + clr + wall, by1 + clr + wall
    shell = box(mc, ox0, oy0, ox1, oy1, z_bot, z_top, "enclosure")
    fillet_edges(mc, shell, vertical, 3.0)
    fillet_edges(mc, shell, lambda e: not vertical(e), 1.0)
    # cavity
    box(mc, bx0 - clr, by0 - clr, bx1 + clr, by1 + clr, z_bot + 0.8, z_top - 0.8, "cavity",
        op=adsk.fusion.FeatureOperations.CutFeatureOperation, target=shell)
    # dock contact windows (J1 pads at board x 2.79/5.33/7.87/10.41, y 18.2; KiCad y-down -> STEP y-up)
    for px in (6.6 - 3.81, 6.6 - 1.27, 6.6 + 1.27, 6.6 + 3.81):
        cyl_cut(mc, shell, bx0 + px, by1 - 18.2, 1.8, z_top - 1.0, z_top + 0.1)
    # LED light-pipe window (D1 at 15.2, 10.4)
    cyl_cut(mc, shell, bx0 + 15.2, by1 - 10.4, 1.2, z_top - 1.0, z_top + 0.1)
    # strap-cradle snap grooves on the long sides of the base (0.5 deep x 1.2 high)
    for (gx0, gx1) in ((ox0 - 0.1, ox0 + 0.5), (ox1 - 0.5, ox1 + 0.1)):
        box(mc, gx0, oy0 + 4.0, gx1, oy1 - 4.0, z_bot + 1.2, z_bot + 2.4, "groove",
            op=adsk.fusion.FeatureOperations.CutFeatureOperation, target=shell)
    # split shell into lid and base at the PCB bottom face
    pl_in = mc.constructionPlanes.createInput()
    pl_in.setByOffset(mc.xYConstructionPlane, adsk.core.ValueInput.createByReal(bz0 * CM))
    split_pl = mc.constructionPlanes.add(pl_in)
    sp = mc.features.splitBodyFeatures.createInput(shell, split_pl, True)
    mc.features.splitBodyFeatures.add(sp)
    bodies = [b for b in mc.bRepBodies if b.name.startswith("enclosure") or b.name == "enclosure"]
    lid = base = None
    for b in mc.bRepBodies:
        if b == cell:
            continue
        if b.boundingBox.minPoint.z / CM > bz0 - 0.01:
            lid = b
        else:
            base = b
    lid.name, base.name = "lid (PC/ABS, 0.8 mm)", "base (PC/ABS, 0.8 mm, skin side)"
    lid.opacity = 0.25
    # appearance
    try:
        lib = app.materialLibraries.itemByName("Fusion Appearance Library")
        ap = lib.appearances.itemByName("Plastic - Glossy (White)") or lib.appearances.itemByName("Plastic - Matte (White)")
        if ap:
            for b in (lid, base):
                b.appearance = ap
        cap = lib.appearances.itemByName("Aluminum - Satin") or lib.appearances.itemByName("Steel - Satin")
        if cap:
            cell.appearance = cap
    except Exception as e:
        print("appearance", e)

    # ---------------------------------------------------------------- numbers for R3/R4/O1
    ob = shell.boundingBox if shell.isValid else None
    ex = (ox1 - ox0, oy1 - oy0, z_top - z_bot)
    env_vol = 0.0
    lid_v, base_v, cell_v = lid.volume / CM ** 3 / 1000.0, base.volume / CM ** 3 / 1000.0, cell.volume / CM ** 3 / 1000.0   # cm3
    pcb_v = board.volume / CM ** 3 / 1000.0
    parts_v = 0.0
    for o in [pcb_occ] + list(pcb_occ.component.allOccurrences):
        comp = o.component if o != pcb_occ else pcb_occ.component
        for b in comp.bRepBodies:
            if b != board:
                parts_v += b.volume / CM ** 3 / 1000.0
    # exterior volume of the rounded envelope (sum of solids + cavity) - computed as bounding volume of lid+base union
    tm = adsk.fusion.TemporaryBRepManager.get()
    u = tm.copy(lid)
    tm.booleanOperation(u, tm.copy(base), adsk.fusion.BooleanTypes.UnionBooleanType)
    filled = u.volume / 1000.0 * 1.0   # cm3 of plastic
    box_v = ex[0] * ex[1] * ex[2] / 1000.0
    m_plastic = (lid_v + base_v) * 1.20          # PC/ABS 1.20 g/cm3
    m_cell = 3.2                                 # Jauch LP402025 (EST from 0.52 Wh, ~165 Wh/kg) - verify on scale
    m_pcb = pcb_v * 1.85                         # FR-4
    m_parts = 0.55                               # EST: BNO085 0.08 g, WSON8 0.25 g, QFN40 0.06 g, passives - verify
    m_misc = 0.25                                # gasket, light pipe, foam, adhesive (EST)
    mass = m_plastic + m_cell + m_pcb + m_parts + m_misc
    res = dict(envelope_mm=[round(v, 2) for v in ex], envelope_box_cm3=round(box_v, 3),
               lid_cm3=round(lid_v, 3), base_cm3=round(base_v, 3), cell_cm3=round(cell_v, 3), pcb_cm3=round(pcb_v, 3),
               parts_3d_cm3=round(parts_v, 3),
               mass_g=dict(plastic=round(m_plastic, 2), cell=m_cell, pcb=round(m_pcb, 2), parts=m_parts, misc=m_misc, total=round(mass, 2)),
               stack_mm=dict(base=0.8, gap=0.2, cell=4.0, foam=0.2, pcb=round(bz1 - bz0, 2), parts=round(ztop_parts - bz1, 2), gap_top=0.2, lid=0.8))
    print(json.dumps(res))
    json.dump(res, open(os.path.join(HERE, "node_mass.json"), "w"), indent=1)

    # ---------------------------------------------------------------- views + exports
    vp = app.activeViewport
    cam = vp.camera
    cam.viewOrientation = adsk.core.ViewOrientations.IsoTopRightViewOrientation
    cam.isFitView = True
    vp.camera = cam
    vp.refresh()
    vp.saveAsImageFile(os.path.join(HERE, "node_iso.png"), 1600, 1100)
    cam = vp.camera
    cam.viewOrientation = adsk.core.ViewOrientations.TopViewOrientation
    cam.isFitView = True
    vp.camera = cam
    vp.refresh()
    vp.saveAsImageFile(os.path.join(HERE, "node_top.png"), 1600, 1100)
    cam = vp.camera
    cam.viewOrientation = adsk.core.ViewOrientations.FrontViewOrientation
    cam.isFitView = True
    vp.camera = cam
    vp.refresh()
    vp.saveAsImageFile(os.path.join(HERE, "node_front.png"), 1600, 1100)
    cam = vp.camera
    cam.viewOrientation = adsk.core.ViewOrientations.IsoTopRightViewOrientation
    cam.isFitView = True
    vp.camera = cam
    em = design.exportManager
    em.execute(em.createFusionArchiveExportOptions(os.path.join(HERE, "node_assembly.f3d")))
    em.execute(em.createSTEPExportOptions(os.path.join(HERE, "node_assembly.step")))
    print("done")
