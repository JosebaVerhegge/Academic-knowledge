# Run once as Administrator. Only the Ollama executables in this project
# are affected; loopback remains available for the application API.
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$remote = @('0.0.0.0-126.255.255.255', '128.0.0.0-255.255.255.255', '::2-ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff')
$programs = @{
    'AcademicKnowledge-Ollama-Offline' = 'runtimes\ollama\ollama.exe'
    'AcademicKnowledge-OllamaRunner-Offline' = 'runtimes\ollama\lib\ollama\llama-server.exe'
}
foreach ($name in $programs.Keys) {
    $program = Join-Path $projectRoot $programs[$name]
    if (-not (Test-Path -LiteralPath $program)) { throw "No existe: $program" }
    $rule = Get-NetFirewallRule -Name $name -ErrorAction SilentlyContinue
    if ($rule) {
        $application = $rule | Get-NetFirewallApplicationFilter
        if ($application.Program -ne $program) { throw "La regla $name pertenece a otra ubicacion." }
        $rule | Set-NetFirewallRule -Enabled True -Direction Outbound -Action Block -Profile Any -RemoteAddress $remote
    } else {
        New-NetFirewallRule -Name $name -DisplayName $name -Direction Outbound -Program $program `
            -Action Block -Profile Any -RemoteAddress $remote -Enabled True | Out-Null
    }
}
Get-NetFirewallRule -Name 'AcademicKnowledge-Ollama*-Offline' |
    Select-Object Name, Enabled, Direction, Action |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $projectRoot 'artifacts\firewall-status.json') -Encoding UTF8
