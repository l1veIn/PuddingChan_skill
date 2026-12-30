param(
    [switch]$Offline,
    [uri]$ReleaseUrl,
    [ValidatePattern('^[a-fA-F0-9]{64}$')][string]$Sha256
)
$ErrorActionPreference = "Stop"
$local = Join-Path $env:LOCALAPPDATA "PuddingChan\bin\pudding.exe"
function Test-PuddingBinary([string]$File) {
    if (-not [IO.Path]::IsPathRooted($File) -or [IO.Path]::GetExtension($File) -ne ".exe") {
        throw "Expected an absolute EXE path."
    }
    if ($Sha256 -and (Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash -ne $Sha256) {
        throw "SHA-256 mismatch. No install was performed."
    }
    $version = & $File --version --json
    if ($LASTEXITCODE -ne 0) { throw "Unable to query local CLI." }
    $record = $version | ConvertFrom-Json
    if ($record.name -ne 'pudding' -or -not $record.version) { throw "Invalid CLI identity." }
    Write-Output ("pudding " + $record.version)
}
if ($env:PUDDING_BIN) { Test-PuddingBinary $env:PUDDING_BIN; exit 0 }
if (Test-Path -LiteralPath $local -PathType Leaf) { Test-PuddingBinary $local; exit 0 }
$found = Get-Command pudding.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if ($found) { Test-PuddingBinary $found.Source; exit 0 }
if ($Offline -or $env:PUDDING_OFFLINE -eq "1" -or -not $ReleaseUrl -or -not $Sha256) {
    throw "No verified local CLI. Use the desktop installer or supply a trusted ReleaseUrl and Sha256."
}
if ($ReleaseUrl.Scheme -ne "https" -or $ReleaseUrl.UserInfo -or $ReleaseUrl.Query -or $ReleaseUrl.Host -notin @("github.com","pudding.repochan.com")) {
    throw "Expected an official HTTPS release."
}
$folder = Split-Path -Parent $local
New-Item -ItemType Directory -Path $folder -Force | Out-Null
$tmp = Join-Path $folder (([Guid]::NewGuid().ToString("N")) + ".exe")
try {
    Invoke-WebRequest -Uri $ReleaseUrl -OutFile $tmp -UseBasicParsing -TimeoutSec 120
    Test-PuddingBinary $tmp
    [IO.File]::Move($tmp, $local)
} finally {
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp }
}
