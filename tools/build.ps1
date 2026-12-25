$ErrorActionPreference="Stop"
Set-Location -LiteralPath (Split-Path $PSScriptRoot)
$env:PYTHONUTF8="1"
$python=Join-Path $PWD '.venv/Scripts/python.exe'
& $python -m PyInstaller --noconfirm --name Tuhe --onedir --windowed --icon static/logo.ico --distpath .work/dist --workpath .work/build --specpath . --add-data "static:static" --add-data "models:models" --collect-binaries onnxruntime --exclude-module sympy --exclude-module setuptools --exclude-module pip --exclude-module matplotlib --exclude-module IPython --exclude-module scipy app.py
if($LASTEXITCODE -ne 0) {throw 'Build failed'}
$dest='交付/图核'
New-Item -ItemType Directory -Force -Path $dest | Out-Null
foreach ($p in @('.work/dist/Tuhe/Tuhe.exe','.work/dist/Tuhe/_internal','demo','licenses','使用说明.txt','LICENSE','vision-plus')) {
    if (Test-Path -LiteralPath $p) { Copy-Item -LiteralPath $p -Destination $dest -Recurse -Force }
}
Write-Host 'Built' (Resolve-Path $dest)
