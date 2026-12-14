# Runs ON the Windows host: pg_dump of every DB + configs + models into backups\<UTC timestamp>\, keeps 14.
# Prints the backup folder name as the last line (used by scripts/pull-from-win.sh).
param([string]$Root = 'C:\freqai-trader')
$ErrorActionPreference = 'Continue'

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
Set-Location $Root
Use-SshDockerConfig $Root
$ts = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
$dir = Join-Path 'backups' $ts
New-Item -ItemType Directory -Force $dir | Out-Null
foreach ($db in 'ft_ml', 'ft_baseline', 'ft_futures', 'ft_live', 'control') {
    # Dump inside the container and copy the file out: PowerShell pipes would corrupt binary output.
    docker compose --env-file .env exec -T postgres sh -c "pg_dump -U `"`$POSTGRES_USER`" -Fc $db > /tmp/$db.dump" 2>&1 | Out-Null
    docker compose --env-file .env cp "postgres:/tmp/$db.dump" (Join-Path $dir "$db.dump") 2>&1 | Out-Null
    docker compose --env-file .env exec -T postgres rm -f "/tmp/$db.dump" 2>&1 | Out-Null
}
tar -czf (Join-Path $dir 'config.tgz') user_data/config user_data/strategies
if (Test-Path 'user_data\models') { tar -czf (Join-Path $dir 'models.tgz') user_data/models }
Get-ChildItem backups -Directory | Sort-Object Name -Descending | Select-Object -Skip 14 | Remove-Item -Recurse -Force
Write-Output $ts
