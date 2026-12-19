$ErrorActionPreference = "Stop"

$root = $PSScriptRoot
$agentDir = Join-Path $root "Agent"
$storefrontDir = Join-Path $root "apps\storefront"

function Start-ServiceTerminal {
    param(
        [Parameter(Mandatory = $true)]
        [string] $Title,

        [Parameter(Mandatory = $true)]
        [string] $WorkingDirectory,

        [Parameter(Mandatory = $true)]
        [string] $Command
    )

    Start-Process `
        -FilePath "powershell.exe" `
        -ArgumentList @(
            "-NoExit",
            "-NoProfile",
            "-Command",
            "Set-Location -LiteralPath '$($WorkingDirectory.Replace("'", "''"))'; $Command"
        ) `
        -WindowStyle Normal
}

Write-Host "Starting Spree backend..."
Start-ServiceTerminal `
    -Title "Spree backend" `
    -WorkingDirectory $root `
    -Command "npx spree dev --no-open"

Write-Host "Starting Sushi Agent HTTP server..."
Start-ServiceTerminal `
    -Title "Sushi Agent" `
    -WorkingDirectory $agentDir `
    -Command "& '.\.venv\Scripts\python.exe' -m app.sushi_server"

Write-Host "Starting storefront..."
Start-ServiceTerminal `
    -Title "Storefront" `
    -WorkingDirectory $storefrontDir `
    -Command "npm run dev"

Write-Host ""
Write-Host "Spree backend:  http://localhost:3000"
Write-Host "Sushi Agent:    http://localhost:8000"
Write-Host "Storefront:     http://localhost:3001"
