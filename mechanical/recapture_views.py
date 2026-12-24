import adsk.core, adsk.fusion, os
HERE = r"C:\path\to\wireless-imu-strap\mechanical"

def shot(vp, orient, name):
    cam = vp.camera
    cam.viewOrientation = orient
    cam.isFitView = True
    vp.camera = cam
    vp.fit()
    vp.refresh()
    vp.saveAsImageFile(os.path.join(HERE, name), 1600, 1100)

def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    print("doc", app.activeDocument.name)
    root = design.rootComponent
    for occ in root.allOccurrences:
        for pl in occ.component.constructionPlanes:
            pl.isLightBulbOn = False
    for pl in root.constructionPlanes:
        pl.isLightBulbOn = False
    try:
        app.userInterface.commandDefinitions.itemById("ViewLayoutGridCommand")
    except Exception:
        pass
    root.isOriginFolderLightBulbOn = False
    vp = app.activeViewport
    shot(vp, adsk.core.ViewOrientations.IsoTopRightViewOrientation, "node_iso.png")
    shot(vp, adsk.core.ViewOrientations.TopViewOrientation, "node_top.png")
    shot(vp, adsk.core.ViewOrientations.FrontViewOrientation, "node_front.png")
    # exploded-style view: hide lid
    mech = [o for o in root.occurrences if o.component.name == "node_mechanics"][0]
    lid = [b for b in mech.component.bRepBodies if b.name.startswith("lid")][0]
    lid.isLightBulbOn = False
    shot(vp, adsk.core.ViewOrientations.IsoTopLeftViewOrientation, "node_open.png")
    lid.isLightBulbOn = True
    shot(vp, adsk.core.ViewOrientations.IsoTopRightViewOrientation, "node_iso.png")
    em = design.exportManager
    em.execute(em.createFusionArchiveExportOptions(os.path.join(HERE, "node_assembly.f3d")))
    print("ok")
