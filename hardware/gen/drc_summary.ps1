param([string]$board)
# Runs KiCad DRC on hardware/<board> and prints violations by type and the unconnected pairs.
$h = Split-Path $PSScriptRoot -Parent
$out = "$h\route\$board-drc.json"
& "C:\Program Files\KiCad\10.0\bin\kicad-cli.exe" pcb drc --format json --severity-all -o $out "$h\$board\$board.kicad_pcb" | Out-Null
$j = Get-Content $out -Raw | ConvertFrom-Json
"[$board] violations: $($j.violations.Count)   unconnected: $($j.unconnected_items.Count)"
$j.violations | Group-Object type | ForEach-Object { "  {0,4} {1}" -f $_.Count, $_.Name }
$j.violations | Where-Object { $_.type -notin 'silk_edge_clearance','silk_overlap','isolated_copper','lib_footprint_mismatch','lib_footprint_issues' } | Select-Object -First 25 | ForEach-Object {
    "  V " + $_.type + ': ' + (($_.items | ForEach-Object { $_.description + ' @' + [math]::Round($_.pos.x,2) + ',' + [math]::Round($_.pos.y,2) }) -join ' / ') }
$j.unconnected_items | Select-Object -First 40 | ForEach-Object { "  U " + (($_.items | ForEach-Object { $_.description + ' @' + [math]::Round($_.pos.x,2) + ',' + [math]::Round($_.pos.y,2) }) -join '  <->  ') }
