param([ValidateRange(1, 65535)][int]$Port = 8765)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$recordPath = Join-Path $projectRoot "artifacts\web-$Port.json"
if (-not (Test-Path -LiteralPath $recordPath)) { throw "No hay registro de arranque para el puerto $Port." }
$record = Get-Content -LiteralPath $recordPath -Raw | ConvertFrom-Json
$web = Get-Process -Id $record.pid -ErrorAction SilentlyContinue
if (-not $web) { Write-Host 'La interfaz registrada ya esta detenida.'; exit 0 }
if (-not $record.started -or $web.StartTime.ToUniversalTime().ToString('o') -ne $record.started) {
    throw 'El PID registrado no corresponde al arranque guardado; no se detiene ningun proceso.'
}
$candidates = @(Get-CimInstance Win32_Process -Filter "ParentProcessId=$($web.Id)" | Where-Object { $_.Name -eq 'python.exe' }) +
    @(Get-CimInstance Win32_Process -Filter "ProcessId=$($web.Id)")
foreach ($candidate in $candidates) {
    if ($candidate.Name -ne 'python.exe' -or -not $candidate.CommandLine -or
        $candidate.CommandLine.IndexOf($projectRoot, [StringComparison]::OrdinalIgnoreCase) -lt 0 -or
        $candidate.CommandLine -notmatch '-m\s+academic_knowledge\.cli\b' -or
        $candidate.CommandLine -notmatch "--port\s+$Port(\s|$)") {
        throw 'El proceso no coincide con la interfaz de este proyecto; no se detiene.'
    }
}
foreach ($candidate in $candidates) { Stop-Process -Id $candidate.ProcessId -ErrorAction SilentlyContinue }
Remove-Item -LiteralPath $recordPath
Write-Host "Interfaz del puerto $Port detenida. GROBID y Ollama permanecen activos."
