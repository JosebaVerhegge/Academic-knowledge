param(
    [string]$Library = 'data/pilot',
    [ValidateRange(1, 65535)][int]$Port = 8765,
    [switch]$Foreground
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$ollama = Join-Path $projectRoot 'runtimes\ollama\ollama.exe'
$model = Join-Path $projectRoot 'models\multilingual-e5-small'
$logs = Join-Path $projectRoot 'artifacts'
$libraryPath = if ([IO.Path]::IsPathRooted($Library)) { $Library } else { Join-Path $projectRoot $Library }

foreach ($required in @($python, $ollama, (Join-Path $model 'modules.json'))) {
    if (-not (Test-Path -LiteralPath $required)) { throw "Falta un componente local: $required" }
}
New-Item -ItemType Directory -Force -Path $logs | Out-Null

function Test-LocalService([string]$Url) {
    try { Invoke-RestMethod -Uri $Url -TimeoutSec 3 | Out-Null; return $true }
    catch { return $false }
}

function Wait-LocalService([string]$Url) {
    $deadline = (Get-Date).AddSeconds(120)
    while ((Get-Date) -lt $deadline) {
        if (Test-LocalService $Url) { return }
        Start-Sleep -Seconds 2
    }
    throw "El servicio no responde: $Url. Consulta los registros en artifacts."
}

# The firewall rule is installed after the explicit model download; runtime
# startup must never silently remove the outbound restriction.
$programs = @{
    'AcademicKnowledge-Ollama-Offline' = $ollama
    'AcademicKnowledge-OllamaRunner-Offline' = Join-Path $projectRoot 'runtimes\ollama\lib\ollama\llama-server.exe'
}
$expectedRemote = @('0.0.0.0-126.255.255.255', '128.0.0.0-255.255.255.255', '::2-ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff')
foreach ($name in $programs.Keys) {
    $rule = Get-NetFirewallRule -PolicyStore ActiveStore -Name $name -ErrorAction SilentlyContinue
    if (-not $rule -or $rule.Enabled -ne 'True' -or $rule.Direction -ne 'Outbound' -or $rule.Action -ne 'Block' -or $rule.Profile -ne 'Any') {
        throw "Falta la regla de salida activa $name o su configuracion no es valida."
    }
    $filter = $rule | Get-NetFirewallApplicationFilter
    $addresses = $rule | Get-NetFirewallAddressFilter
    $ports = $rule | Get-NetFirewallPortFilter
    if ($filter.Program -ne $programs[$name] -or
        (Compare-Object @($addresses.RemoteAddress) $expectedRemote) -or
        $ports.Protocol -ne 'Any' -or $ports.LocalPort -ne 'Any' -or $ports.RemotePort -ne 'Any') {
        throw "La regla $name no protege todos los destinos externos de este ejecutable."
    }
}
if (Get-NetFirewallProfile -PolicyStore ActiveStore | Where-Object { $_.Enabled -ne 'True' }) {
    throw 'Hay un perfil de cortafuegos desactivado; no se puede confirmar el aislamiento de Ollama.'
}

# These project containers are created during the initial local setup.
foreach ($container in @('academic-knowledge-grobid', 'academic-knowledge-grobid-access')) {
    & docker start $container | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "No se pudo iniciar $container. Comprueba Docker Desktop." }
}

$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_MODELS = Join-Path $projectRoot 'models\ollama'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:HF_HUB_DISABLE_TELEMETRY = '1'
$env:OMP_NUM_THREADS = '4'

if (-not (Test-LocalService 'http://127.0.0.1:11434/api/version')) {
    Start-Process -FilePath $ollama -ArgumentList 'serve' -WorkingDirectory $projectRoot -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $logs 'ollama-stdout.log') `
        -RedirectStandardError (Join-Path $logs 'ollama-stderr.log') | Out-Null
}
Wait-LocalService 'http://127.0.0.1:8070/api/isalive'
Wait-LocalService 'http://127.0.0.1:11434/api/version'
$models = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 5
if (-not ($models.models | Where-Object { $_.name -eq 'qwen3:4b' })) { throw 'Falta el modelo local qwen3:4b.' }

$url = "http://127.0.0.1:$Port"
if (Test-LocalService "$url/") { throw "El puerto $Port ya esta ocupado. Comprueba la interfaz existente o elige otro con -Port." }
if ($Foreground) {
    Write-Host 'Ctrl+C detiene la interfaz.'
    & $python -m academic_knowledge.cli --library $libraryPath web --model $model --port $Port --ollama-model qwen3:4b --ollama-offline-confirmed
    exit $LASTEXITCODE
}

# A detached process survives the terminal/agent session that starts it.
$arguments = '-m academic_knowledge.cli --library "{0}" web --model "{1}" --port {2} --ollama-model qwen3:4b --ollama-offline-confirmed' -f $libraryPath, $model, $Port
$web = Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $projectRoot -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $logs "web-$Port-stdout.log") `
    -RedirectStandardError (Join-Path $logs "web-$Port-stderr.log")
@{ pid = $web.Id; started = $web.StartTime.ToUniversalTime().ToString('o'); library = $libraryPath; model = $model; url = $url } |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $logs "web-$Port.json") -Encoding UTF8
Wait-LocalService "$url/"
if ($web.HasExited) { throw "La interfaz termino al arrancar. Consulta artifacts/web-$Port-stderr.log." }
Write-Host "Academic Knowledge: $url"
Write-Host "Interfaz en segundo plano (PID $($web.Id)). Registros en artifacts/web-$Port-*.log."
