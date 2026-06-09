Set-Location -LiteralPath $PSScriptRoot
$env:PYGAME_HIDE_SUPPORT_PROMPT = "1"
python -m PyInstaller .\OpenClip.spec --noconfirm --clean
$zipPath = Join-Path $PSScriptRoot "OpenClip-shareable.zip"
if (Test-Path -LiteralPath $zipPath) {
    Remove-Item -LiteralPath $zipPath -Force
}
Compress-Archive -LiteralPath (Join-Path $PSScriptRoot "dist\OpenClip") -DestinationPath $zipPath -CompressionLevel Optimal
Write-Host ""
Write-Host "Built OpenClip at:"
Write-Host (Join-Path $PSScriptRoot "dist\OpenClip\OpenClip.exe")
Write-Host "Shareable package:"
Write-Host $zipPath
