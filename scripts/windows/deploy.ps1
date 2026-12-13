# Runs ON the Windows host (called by scripts/deploy-win.sh from the Mac). Idempotent.
# 1) one-time host setup (WSL memory cap, Docker Desktop autostart), 2) start Docker Desktop if needed,
# 3) replace code with the shipped release, keep runtime data, 4) build + start the dry-run stack.
param([string]$Root = 'C:\freqai-trader', [string]$Incoming = 'C:\freqai-trader-incoming')
$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8

# Over ssh there is no Windows credential vault, and Docker's credential helpers fail even for public
# images ("A specified logon session does not exist"). Docker CLI also auto-detects those helpers when
# config.json names none, so we point it at our own helper that always answers "no credentials".
function Use-SshDockerConfig([string]$Root) {
    $cfgDir = Join-Path $Root '.docker-ssh'
    New-Item -ItemType Directory -Force $cfgDir | Out-Null
    $utf8 = New-Object Text.UTF8Encoding $false
    $helper = "@echo off`r`nif `"%1`"==`"get`" (`r`n  echo credentials not found in native keychain`r`n  exit /b 1`r`n)`r`nif `"%1`"==`"list`" (`r`n  echo {}`r`n  exit /b 0`r`n)`r`nexit /b 0`r`n"
    [IO.File]::WriteAllText((Join-Path $cfgDir 'docker-credential-anon.cmd'), $helper, $utf8)
    [IO.File]::WriteAllText((Join-Path $cfgDir 'config.json'), '{"auths":{},"credsStore":"anon"}', $utf8)
    $env:DOCKER_CONFIG = $cfgDir
    $env:PATH = "$cfgDir;$env:PATH"
    $env:DOCKER_HOST = 'npipe:////./pipe/dockerDesktopLinuxEngine'
}

function Test-Docker { docker info *> $null; return ($LASTEXITCODE -eq 0) }

# --- 1. Host setup (only while Docker/WSL is stopped, so nothing running is affected) ---
if (-not (Test-Docker)) {
    $wslcfg = Join-Path $env:USERPROFILE '.wslconfig'
    if (-not (Test-Path $wslcfg)) {
        # Cap the Linux VM so the host's other programs keep their memory and CPU.
        "[wsl2]`nmemory=10GB`nprocessors=6`nswap=4GB`n" | Set-Content -Encoding ASCII $wslcfg
        Write-Output "Created $wslcfg (memory=10GB, processors=6)"
    }
    $settings = Join-Path $env:APPDATA 'Docker\settings-store.json'
    if (Test-Path $settings) {
        $raw = [IO.File]::ReadAllText($settings)
        if ($raw -match '"AutoStart":\s*false') {
            Copy-Item $settings "$settings.prev-freqai" -Force
            # Change only this value and write WITHOUT a BOM: Docker Desktop cannot parse a UTF-8 BOM.
            $raw = $raw -replace '"AutoStart":\s*false', '"AutoStart": true'
            [IO.File]::WriteAllText($settings, $raw, (New-Object Text.UTF8Encoding $false))
            Write-Output 'Docker Desktop: AutoStart enabled (starts after Windows login)'
        }
    }
}

# --- 2. Start Docker Desktop in the user's desktop session (ssh is a hidden session) ---
if (-not (Test-Docker)) {
    $task = 'FreqaiDockerStart'
    $action = New-ScheduledTaskAction -Execute 'C:\Program Files\Docker\Docker\Docker Desktop.exe'
    $taskSettings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit 0
    $principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive
    Register-ScheduledTask -TaskName $task -Action $action -Settings $taskSettings -Principal $principal -Force | Out-Null
    try { Start-ScheduledTask -TaskName $task; Start-Sleep -Seconds 10 }
    finally { Unregister-ScheduledTask -TaskName $task -Confirm:$false }   # never leave a task behind
    Write-Output 'Starting Docker Desktop...'
    for ($i = 0; $i -lt 60 -and -not (Test-Docker); $i++) { Start-Sleep -Seconds 5 }
    if (-not (Test-Docker)) { Write-Output 'ERROR: Docker did not start in 5 minutes'; exit 1 }
}
Write-Output ('Docker: ' + (docker version --format '{{.Server.Version}}'))

# --- 3. Replace code, keep runtime data (user_data\data, models, logs; backups; postgres volume) ---
New-Item -ItemType Directory -Force $Root | Out-Null
foreach ($d in 'control', 'docker', 'scripts', 'user_data\config', 'user_data\strategies') {
    $p = Join-Path $Root $d
    if (Test-Path $p) { Remove-Item -Recurse -Force $p }
}
tar -xf (Join-Path $Incoming 'release.tar') -C $Root
if ($LASTEXITCODE -ne 0) { Write-Output 'ERROR: unpacking release failed'; exit 1 }
Move-Item -Force (Join-Path $Incoming 'env') (Join-Path $Root '.env')   # secrets do not stay in incoming
Remove-Item -Force (Join-Path $Incoming 'release.tar')

# --- 4. Build and start ---
Set-Location $Root
Use-SshDockerConfig $Root
docker compose --env-file .env up -d --build --remove-orphans 2>&1 | Select-Object -Last 12
if ($LASTEXITCODE -ne 0) { Write-Output 'ERROR: docker compose up failed'; exit 1 }
docker compose --env-file .env ps --format 'table {{.Service}}\t{{.State}}\t{{.Status}}'
