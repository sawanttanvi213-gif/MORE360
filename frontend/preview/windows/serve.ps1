# Serves the MORE360 preview on this computer only. Needs nothing beyond Windows PowerShell.
param([switch]$NoBrowser)
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot 'site'))
$types = @{ '.html' = 'text/html; charset=utf-8'; '.js' = 'text/javascript; charset=utf-8'; '.css' = 'text/css; charset=utf-8'; '.json' = 'application/json; charset=utf-8'; '.png' = 'image/png'; '.webp' = 'image/webp'; '.woff2' = 'font/woff2' }

$listener = $null
foreach ($port in 3000..3009) {
  $try = New-Object System.Net.HttpListener
  $try.Prefixes.Add("http://localhost:$port/")
  try { $try.Start(); $listener = $try; break } catch { $reason = $_.Exception.Message; $try.Close() }
}
if (-not $listener) { Write-Host "`n  MORE360 could not start on ports 3000 to 3009.`n  Windows says: $reason`n"; exit 1 }

$address = "http://localhost:$port"
Write-Host "`n  MORE360 is running at $address`n`n  Keep this window open while you use it. Close it to stop.`n"
if (-not $NoBrowser) { Start-Process $address }

while ($listener.IsListening) {
  $context = $listener.GetContext()
  $response = $context.Response
  try {
    $name = [Uri]::UnescapeDataString($context.Request.Url.AbsolutePath).TrimStart('/')
    if (-not $name) { $name = 'index.html' }
    $file = [IO.Path]::GetFullPath((Join-Path $root $name))
    if ($file.StartsWith($root + [IO.Path]::DirectorySeparatorChar) -and (Test-Path -LiteralPath $file -PathType Leaf)) {
      $type = $types[[IO.Path]::GetExtension($file).ToLower()]
      if (-not $type) { $type = 'application/octet-stream' }
      $bytes = [IO.File]::ReadAllBytes($file)
      $response.ContentType = $type
      $response.Headers.Add('Cache-Control', 'no-cache')
      $response.ContentLength64 = $bytes.Length
      if ($context.Request.HttpMethod -ne 'HEAD') { $response.OutputStream.Write($bytes, 0, $bytes.Length) }
    } else { $response.StatusCode = 404 }
  } catch { } # The browser closed the connection early.
  finally { try { $response.Close() } catch { } }
}
