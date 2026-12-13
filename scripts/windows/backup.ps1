# Runs ON the Windows host: pg_dump of every DB + configs + models into backups\<UTC timestamp>\, keeps 14.
# Prints the backup folder name as the last line (used by scripts/pull-from-win.sh).
param([string]$Root = 'C:\freqai-trader')
$ErrorActionPreference = 'Continue'
Set-Location $Root
$ts = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
$dir = Join-Path 'backups' $ts
New-Item -ItemType Directory -Force $dir | Out-Null
foreach ($db in 'ft_ml', 'ft_baseline', 'ft_live', 'control') {
    # Dump inside the container and copy the file out: PowerShell pipes would corrupt binary output.
    docker compose --env-file .env exec -T postgres sh -c "pg_dump -U `"`$POSTGRES_USER`" -Fc $db > /tmp/$db.dump" 2>&1 | Out-Null
    docker compose --env-file .env cp "postgres:/tmp/$db.dump" (Join-Path $dir "$db.dump") 2>&1 | Out-Null
    docker compose --env-file .env exec -T postgres rm -f "/tmp/$db.dump" 2>&1 | Out-Null
}
tar -czf (Join-Path $dir 'config.tgz') user_data/config user_data/strategies
if (Test-Path 'user_data\models') { tar -czf (Join-Path $dir 'models.tgz') user_data/models }
Get-ChildItem backups -Directory | Sort-Object Name -Descending | Select-Object -Skip 14 | Remove-Item -Recurse -Force
Write-Output $ts
