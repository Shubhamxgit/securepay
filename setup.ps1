$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function New-DemoSecret {
    $bytes = New-Object byte[] 24
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return [Convert]::ToBase64String($bytes)
}
if (!(Test-Path .env.wallet)) {
    @("DB_PASSWORD=$(New-DemoSecret)", "DEMO_PASSWORD=$(New-DemoSecret)", "REVIEW_PASSWORD=$(New-DemoSecret)") | Set-Content .env.wallet -Encoding ascii
}
$values = Get-Content .env.wallet | ConvertFrom-StringData
@("SecurePay local simulation only - http://127.0.0.1:8082", "", "Customer: ananya@securepay.invalid", "Password: $($values.DEMO_PASSWORD)", "", "Reviewer: reviewer@securepay.invalid", "Password: $($values.REVIEW_PASSWORD)") | Set-Content Access.local.txt -Encoding ascii
Write-Host "Open Access.local.txt for the local demo logins. Keep it private."
$env:DB_PASSWORD = $values.DB_PASSWORD
$env:DEMO_PASSWORD = $values.DEMO_PASSWORD
$env:REVIEW_PASSWORD = $values.REVIEW_PASSWORD
docker compose --env-file .env.wallet up -d --build
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
for ($i=0; $i -lt 90; $i++) {
    try {
        if ((Invoke-RestMethod http://127.0.0.1:8082/api/health -TimeoutSec 2).status -eq 'UP') {
            Write-Host 'Open http://127.0.0.1:8082'
            exit 0
        }
    } catch {}
    Start-Sleep -Seconds 2
}
throw "Check docker compose --env-file .env.wallet logs app"
