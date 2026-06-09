Set-Location -LiteralPath $PSScriptRoot
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"
$pythonw = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $pythonw) {
    $pythonw = "pythonw.exe"
}
Start-Process -FilePath $pythonw -ArgumentList "-m", "openclip.gui" -WorkingDirectory $PSScriptRoot -WindowStyle Hidden
