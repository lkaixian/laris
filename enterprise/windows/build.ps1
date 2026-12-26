# Builds LARIS-Enterprise-<version>.exe from the committed files of this checkout (web/dist must have been built). Used by .github/workflows/enterprise.yml.
#   pwsh enterprise/windows/build.ps1 [-Version 2026.0.0.BETA] [-Out out] [-Fast]   -Fast: a bigger file with src\ not compiled, for tests. Needs Python 3.14 with pip, Visual C++ Build Tools, 7-Zip and Inno Setup 6
# Raising a part: change its address and SHA-256 here. A security fix in any of them needs a new LARIS-Enterprise.exe.
param([string]$Version = '', [string]$Out = 'out', [switch]$Fast, [string]$Parts = "$env:TEMP\laris-parts")
$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'
$Root = (Resolve-Path "$PSScriptRoot\..\..").Path
Set-Location $Root
if (-not $Version) { $Version = (Get-Content VERSION -TotalCount 1).Trim() }
$Need = @{
    'python.zip'   = 'https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip', '52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964'
    'pgsql.zip'    = 'https://get.enterprisedb.com/postgresql/postgresql-16.16-1-windows-x64-binaries.zip', '5c0d06f3d26a929ecb36dd931409f1e51a4181355794a259b90aae8bffc57a9f'
    'tesseract.exe' = 'https://github.com/UB-Mannheim/tesseract/releases/download/v5.4.0.20240606/tesseract-ocr-w64-setup-5.4.0.20240606.exe', 'c885fff6998e0608ba4bb8ab51436e1c6775c2bafc2559a19b423e18678b60c9'
    'caddy.zip'    = 'https://github.com/caddyserver/caddy/releases/download/v2.11.9/caddy_2.11.9_windows_amd64.zip', 'ad93112d335ee687100c4c9f11bced16ca590377976b7fe7883882b9e797e472'
    'cloudflared.exe' = 'https://github.com/cloudflare/cloudflared/releases/download/2026.12.2/cloudflared-windows-amd64.exe', '6957105acaf646bd45a85f651057bde93738a7124dc41d6324f8abfe530a7264'
    'rclone.zip'   = 'https://github.com/rclone/rclone/releases/download/v1.76.1/rclone-v1.76.1-windows-amd64.zip', 'dd427474e0cdb8bf1461c742340c893f153ec7bede92e5c1c80659248ec1dfa8'
}
function Run([string]$what) { if ($LASTEXITCODE) { throw "$what failed" } }
New-Item -ItemType Directory -Force $Parts, $Out | Out-Null
$bad = @()
foreach ($n in $Need.Keys) {
    $f = Join-Path $Parts $n; $url, $sha = $Need[$n]
    if (-not (Test-Path $f)) { curl.exe -fsSL --retry 3 -o $f $url; Run "downloading $n" }
    $got = (Get-FileHash $f).Hash.ToLower()
    if ($got -ne $sha) { $bad += "$n is $got, expected '$sha'" }
}
if ($bad) { $bad | Out-Host; throw 'a part is not the file it should be' }

$S = Join-Path $env:TEMP "laris-stage-$([guid]::NewGuid().ToString('N').Substring(0, 8))"
New-Item -ItemType Directory $S | Out-Null
# LARIS, as committed
git -c core.autocrlf=false archive --format=tar -o "$S.tar" HEAD src db scripts config knowledge enterprise docs/ENTERPRISE.md docs/backups.md LICENSE; Run 'git archive'
& "$env:SystemRoot\System32\tar.exe" -xf "$S.tar" -C $S; Run 'tar'
Remove-Item "$S.tar", "$S\enterprise\laris.sh", "$S\enterprise\laris.ps1", "$S\enterprise\LARIS-Enterprise.cmd", "$S\enterprise\windows\setup-docker.iss"
[IO.File]::WriteAllText("$S\VERSION", "$Version`n")
if (-not (Test-Path web\dist\index.html)) { throw 'web/dist is missing: npm ci, npm run build in web/' }
New-Item -ItemType Directory "$S\web" | Out-Null; Copy-Item web\dist "$S\web\dist" -Recurse
# the key goes into src\license.py, which is compiled below: the program answers to it and to no other. enterprise\: the setup reads it, so nobody has to paste it
if ($env:PUBLIC_KEY) {
    if ($Fast) { throw 'a build to hand out (PUBLIC_KEY) is never -Fast: its src\ must be compiled' }
    $k = $env:PUBLIC_KEY.Trim(); $f = "$S\src\license.py"; $t = [IO.File]::ReadAllText($f)
    if ($k -notmatch '^[A-Za-z0-9+/_-]{43}=?$' -or -not $t.Contains('BUILT_IN = ""')) { throw 'PUBLIC_KEY is not a base64 key, or src/license.py has no BUILT_IN = ""' }
    [IO.File]::WriteAllText($f, $t.Replace('BUILT_IN = ""', "BUILT_IN = `"$k`""))
    [IO.File]::WriteAllText("$S\enterprise\license_public.key", $k)
}
# src\ compiled with Cython, so a customer cannot simply edit the licence check out: a deterrent, not a lock (docs/licensing.md). __init__.py files stay as they are.
# annotation_typing=False: type hints stay hints, as in plain Python. Needs the Python of the runtime below and Visual C++ Build Tools
if (-not $Fast) {
    if ((python -c "import sys; print('%d.%d' % sys.version_info[:2])") -ne '3.14') { throw 'compiling needs Python 3.14, the version of the runtime it ships' }
    python -m pip install -q cython==3.3.2 setuptools; Run 'pip install cython'
    Push-Location $S
    $py = @(Get-ChildItem src -Recurse -Filter *.py | Where-Object Name -ne '__init__.py' | Resolve-Path -Relative)
    python -m Cython.Build.Cythonize -i -q "-j$([Environment]::ProcessorCount)" -X language_level=3 -X annotation_typing=False @py | Out-Null; Run 'Cython'
    Pop-Location
    $miss = @($py | Where-Object { -not (Test-Path "$S\$($_ -replace '\.py$', '.cp314-win_amd64.pyd')") })
    if ($miss) { throw "not compiled: $miss" }
    $py | ForEach-Object { Remove-Item "$S\$_", "$S\$($_ -replace '\.py$', '.c')" }
    Remove-Item "$S\build" -Recurse -Force -ErrorAction SilentlyContinue
}
# its own Python (3.14: python.org makes no Windows build of 3.13 any more): the ._pth file keeps it apart from any other Python on the computer
Expand-Archive "$Parts\python.zip" "$S\runtime"
$pth = (Get-Item "$S\runtime\python3*._pth").FullName
[IO.File]::WriteAllText($pth, "$((Get-Item "$S\runtime\python3*.zip").Name)`n.`nLib\site-packages`nimport site`n")
python -m pip install -q --only-binary ':all:' --python-version 3.14 --platform win_amd64 --no-compile --target "$S\runtime\Lib\site-packages" -r requirements.txt; Run 'pip'
# PostgreSQL without its installer, pgAdmin, headers and debug files
Expand-Archive "$Parts\pgsql.zip" "$S\pg"
New-Item -ItemType Directory "$S\pgsql" | Out-Null
foreach ($d in 'bin', 'lib', 'share') { Move-Item "$S\pg\pgsql\$d" "$S\pgsql\$d" }
foreach ($f in Get-ChildItem "$S\pg\pgsql" -File -Filter '*license*') { Move-Item $f.FullName "$S\pgsql" }
Remove-Item "$S\pg" -Recurse -Force
Get-ChildItem "$S\pgsql\lib" -Recurse -Include '*.lib', '*.pdb' | Remove-Item
Get-ChildItem "$S\pgsql\bin" -Filter 'stackbuilder*' | Remove-Item
Remove-Item "$S\pgsql\share\locale", "$S\pgsql\share\doc", "$S\pgsql\share\man" -Recurse -Force -ErrorAction SilentlyContinue
# the Visual C++ runtime it needs, which a clean Windows may not have
$vc = & "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -find 'VC\Redist\MSVC\*\x64\Microsoft.VC*.CRT\*.dll' | Where-Object { $_ -notmatch 'onecore|debug' }
foreach ($n in 'vcruntime140.dll', 'vcruntime140_1.dll', 'msvcp140.dll') {
    $f = @($vc | Where-Object { (Split-Path $_ -Leaf) -eq $n })[-1]
    if (-not $f) { throw "no $n in the Visual C++ redistributable folder" }
    Copy-Item $f "$S\pgsql\bin\$n"
}
# text recognition, HTTPS, copies to storage
& 7z x "$Parts\tesseract.exe" "-o$S\tesseract" -y '-x!$PLUGINSDIR' '-x!*uninstall*' '-x!doc' '-x!*.html' '-x!*.jar' | Out-Null; Run '7z'
Get-ChildItem "$S\tesseract" -Filter '*.exe' | Where-Object Name -ne 'tesseract.exe' | Remove-Item
if (-not (Test-Path "$S\tesseract\tessdata\eng.traineddata")) { throw 'Tesseract has no English data' }
Expand-Archive "$Parts\caddy.zip" "$S\c"; Move-Item "$S\c\caddy.exe" $S; Move-Item "$S\c\LICENSE" "$S\caddy-LICENSE.txt"; Remove-Item "$S\c" -Recurse
Expand-Archive "$Parts\rclone.zip" "$S\r"; Move-Item "$S\r\*\rclone.exe" $S; Remove-Item "$S\r" -Recurse
Copy-Item "$Parts\cloudflared.exe" $S
[IO.File]::WriteAllText("$S\THIRD-PARTY.txt", @"
LARIS Enterprise for Windows brings these programs along, unchanged, each under its own licence:
Python (runtime\LICENSE.txt), PostgreSQL (PostgreSQL Licence, pgsql), Tesseract OCR (Apache-2.0, tesseract), Caddy (Apache-2.0, caddy-LICENSE.txt),
cloudflared (Apache-2.0, https://github.com/cloudflare/cloudflared/blob/master/LICENSE),
rclone (MIT, https://rclone.org/licence), Microsoft Visual C++ runtime (redistributable files), and the Python packages in runtime\Lib\site-packages (each with its licence in its .dist-info folder).
"@)
# what `laris repair` compares with: must stay the last file that is made
$sha = [Security.Cryptography.SHA256]::Create()
$at = @(Get-ChildItem $S -File)[0].DirectoryName.Length + 1  # not $S.Length: $env:TEMP may be a short name (RUNNER~1), which Get-ChildItem writes in full
$list = foreach ($f in Get-ChildItem $S -Recurse -File) { "$([BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes($f.FullName))).Replace('-', '').ToLower())  $($f.FullName.Substring($at).Replace('\', '/'))" }
if (-not ($list -match '^[0-9a-f]{64}  VERSION$')) { throw 'files.sha256 has the wrong paths' }
[IO.File]::WriteAllText("$S\files.sha256", ($list -join "`n") + "`n")
"unpacked: $([math]::Round((Get-ChildItem $S -Recurse -File | Measure-Object Length -Sum).Sum / 1MB)) MB"
$iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (-not (Test-Path $iscc)) { choco install innosetup -y --no-progress | Out-Null; Run 'installing Inno Setup' }
& $iscc /Qp "/DStage=$S" "/DVersion=$Version" "/DPack=$(if ($Fast) { 'lzma2/fast' } else { 'lzma2/max' })" "/O$((Resolve-Path $Out).Path)" enterprise\windows\setup.iss; Run 'Inno Setup'
Remove-Item $S -Recurse -Force
Get-Item "$Out\LARIS-Enterprise-$Version.exe" | ForEach-Object { "$($_.Name)  $([math]::Round($_.Length / 1MB, 1)) MB  SHA-256 $((Get-FileHash $_).Hash)" }
