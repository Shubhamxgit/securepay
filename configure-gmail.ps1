$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (!(Test-Path .env.wallet)) { throw 'Run Present.cmd first to create .env.wallet.' }

$sender = (Read-Host 'Gmail address used to SEND SecurePay codes').Trim()
if ($sender -notmatch '^[^\s@]+@gmail\.com$') { throw 'Enter a Gmail address.' }
$secret = Read-Host 'Google app password (16 characters)' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
try {
    $password = ([Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) -replace '\s', '')
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    $secret.Dispose()
}
if ($password.Length -ne 16) { throw 'Use a 16-character Google app password.' }

$oldSender = $env:GMAIL_SENDER
$oldPassword = $env:GMAIL_APP_PASSWORD
try {
    $env:GMAIL_SENDER = $sender
    $env:GMAIL_APP_PASSWORD = $password
    $files = @('--env-file', '.env.wallet', '-f', 'compose.yaml')
    $localBuild = (Test-Path target/classroom-offline.yaml) -and (Test-Path target/securepay-0.0.1-SNAPSHOT.jar)
    if ($localBuild) { $files += @('-f', 'target/classroom-offline.yaml') }
    $files += @('-f', 'compose.gmail.yaml')
    if ($localBuild) {
        & docker compose @files stop app
        if ($LASTEXITCODE -ne 0) { throw 'Could not stop the app.' }
        try {
            & .\mvnw.cmd -o -DskipTests package
            if ($LASTEXITCODE -ne 0) { throw 'Local Maven build failed.' }
        } catch {
            & docker compose @files start app
            throw
        }
        & docker compose @files up -d --no-deps --no-build --force-recreate app
    } else {
        & docker compose @files up -d --no-deps --build --force-recreate app
    }
    if ($LASTEXITCODE -ne 0) { throw 'Could not recreate the app container.' }
    Write-Host 'Gmail SMTP configured. Allow the app to start, then register with the Gmail address that should receive codes.'
    Write-Host 'The app container retains SMTP credentials in its environment until it is recreated. Keep Docker access private.'
} finally {
    $env:GMAIL_SENDER = $oldSender
    $env:GMAIL_APP_PASSWORD = $oldPassword
    $password = $null
}
