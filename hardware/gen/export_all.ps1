# Exports every manufacturing/review output for node, dongle and dock.
# Usage:  powershell -ExecutionPolicy Bypass -File export_all.ps1
$cli = "C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
$hw  = Split-Path -Parent $PSScriptRoot
foreach ($b in 'node', 'dongle', 'dock') {
    $d = Join-Path $hw $b
    $out = Join-Path $d "out"
    New-Item -ItemType Directory -Force $out, "$out\gerbers", "$out\layers" | Out-Null
    $pcb = "$d\$b.kicad_pcb"; $sch = "$d\$b.kicad_sch"
    & $cli sch export pdf  --output "$out\$b-schematic.pdf" $sch | Out-Null
    & $cli sch erc --severity-all --output "$out\$b-erc.rpt" $sch | Out-Null
    & $cli pcb drc --severity-all --output "$out\$b-drc.rpt" $pcb | Out-Null
    & $cli pcb drc --severity-all --format json --output "$out\$b-drc.json" $pcb | Out-Null
    $cu = if ($b -eq 'dock') { 'F.Cu,B.Cu' } else { 'F.Cu,In1.Cu,In2.Cu,B.Cu' }
    & $cli pcb export pdf --mode-multipage --layers "$cu,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,F.Fab,B.Fab,User.1,User.2,Cmts.User" --common-layers "Edge.Cuts" --include-border-title --sketch-pads-on-fab-layers --crossout-DNP-footprints-on-fab-layers --output "$out\$b-layers.pdf" $pcb | Out-Null
    & $cli pcb export gerbers --output "$out\gerbers" $pcb | Out-Null
    & $cli pcb export drill --output "$out/gerbers/" $pcb | Out-Null
    & $cli pcb export pos --format csv --units mm --output "$out\$b-cpl.csv" $pcb | Out-Null
    & $cli pcb export step --subst-models --output "$out\$b.step" $pcb | Out-Null
    & $cli pcb render --side top --quality high --width 1600 --height 1100 --zoom 0.9 --output "$out\$b-render-top.png" $pcb | Out-Null
    & $cli pcb render --side bottom --quality high --width 1600 --height 1100 --zoom 0.9 --output "$out\$b-render-bottom.png" $pcb | Out-Null
    & $cli pcb render --rotate "-40,0,-30" --perspective --quality high --width 1600 --height 1100 --zoom 0.8 --output "$out\$b-render-iso.png" $pcb | Out-Null
    Write-Output "$b done: $((Get-ChildItem $out -Recurse -File).Count) files"
}
