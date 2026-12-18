# Downloads the 2020 census section lines from ŘSD's public map (scitani.rsd.cz), area by area,
# into the folder "rsd_2020" next to this script. Safe to run again: tiles already saved are skipped.
# Run:  powershell -ExecutionPolicy Bypass -File get_rsd_sections.ps1
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$out = Join-Path $PSScriptRoot 'rsd_2020'
New-Item -ItemType Directory -Force $out | Out-Null
$url = 'https://scitani.rsd.cz/CSD_2020/pages/map/MapObjects.asmx/GetMapObjects'
# Same view size and zoom as the map in the browser (zoom 3, 1:320 000, 924 x 514 px)
$res = 84.66683600033866; $w = 924 * $res; $h = 514 * $res
# Czechia in the S-JTSK grid, with a margin
$X0 = -910000; $X1 = -425000; $Y0 = -1235000; $Y1 = -930000
$n = 0; $failed = 0
for ($x = $X0; $x -lt $X1; $x += 0.95 * $w) {
  for ($y = $Y0; $y -lt $Y1; $y += 0.95 * $h) {
    $n++
    $f = Join-Path $out ('tile_{0:D3}.json' -f $n)
    if (Test-Path $f) { continue }
    $body = @{ mapObjectParams = @{
        zoom = 3; resolution = $res; scale = 320000
        extent = @{ xmin = $x; ymin = $y; xmax = $x + $w; ymax = $y + $h }
        MBR = @{ left = [int]$x; top = [int]($y + $h); right = [int]($x + $w); bottom = [int]$y }
        groupParams = @(
          @{ groupId = 'TrafficSumming2010'; paramType = 'isHidden'; paramValue = $true },
          @{ groupId = 'TrafficSumming2016'; paramType = 'isHidden'; paramValue = $true })
    } } | ConvertTo-Json -Depth 6
    try {
      Invoke-WebRequest -Uri $url -Method Post -ContentType 'application/json; charset=utf-8' -Body $body -OutFile $f -UseBasicParsing
      Write-Host ('tile {0}: {1:N0} bytes' -f $n, (Get-Item $f).Length)
    } catch {
      $failed++; Write-Host ('tile {0}: failed ({1})' -f $n, $_.Exception.Message)
    }
    Start-Sleep -Milliseconds 700
  }
}
Write-Host ("Done: {0} tiles, {1} failed. Files are in {2}" -f $n, $failed, $out)
