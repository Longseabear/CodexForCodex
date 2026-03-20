$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:PATH = "$repoRoot;$env:PATH"
Write-Host "Dev shell configured for CFC."
Write-Host "You can now run: cfc init"
