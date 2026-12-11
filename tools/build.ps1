param(
    [string] $GameDir = (Join-Path $env:USERPROFILE 'Desktop\Six Catrs Under'),
    [string] $BepInExSource = '',
    [switch] $Install
)

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$projectFile = Join-Path $projectRoot 'RTLC.SixCatsUnder.RussianTranslate.csproj'
$assembly = Join-Path $projectRoot 'bin\Release\netstandard2.0\RTLC.SixCatsUnder.RussianTranslate.dll'
$staging = Join-Path $projectRoot 'dist\package'
$archive = Join-Path $projectRoot 'dist\RTLC.SixCatsUnder.RussianTranslate-v0.2.1.zip'
$gameExe = Join-Path $GameDir 'Six Cats Under.exe'
$pluginFolderName = 'RTLC.SixCatsUnder.RussianTranslate'
if ([string]::IsNullOrWhiteSpace($BepInExSource)) { $BepInExSource = $GameDir }
$loaderDll = Join-Path $BepInExSource 'BepInEx\core\BepInEx.dll'

if (-not (Test-Path -LiteralPath $gameExe -PathType Leaf)) { throw "Game executable not found: $gameExe" }
if (-not (Test-Path -LiteralPath $loaderDll -PathType Leaf)) { throw "BepInEx 5 Mono files not found: $loaderDll" }

dotnet build $projectFile -c Release --nologo "-p:GameDir=$GameDir" "-p:BepInExCore=$(Join-Path $BepInExSource 'BepInEx\core')"
if ($LASTEXITCODE -ne 0) { throw 'Russian translation DLL build failed.' }

# dist/package is generated exclusively by this script; never delete the surrounding dist folder.
if (Test-Path -LiteralPath $staging) { Remove-Item -LiteralPath $staging -Recurse -Force }
New-Item -ItemType Directory -Force -Path $staging | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $staging 'BepInEx\plugins\RTLC.SixCatsUnder.RussianTranslate') | Out-Null

Copy-Item -LiteralPath (Join-Path $BepInExSource 'winhttp.dll') -Destination $staging
Copy-Item -LiteralPath (Join-Path $BepInExSource 'doorstop_config.ini') -Destination $staging
Copy-Item -LiteralPath (Join-Path $BepInExSource 'BepInEx\core') -Destination (Join-Path $staging 'BepInEx\core') -Recurse
$pluginDir = Join-Path $staging 'BepInEx\plugins\RTLC.SixCatsUnder.RussianTranslate'
Copy-Item -LiteralPath $assembly -Destination $pluginDir
Copy-Item -LiteralPath (Join-Path $projectRoot 'Translations\ru.tsv') -Destination $pluginDir

foreach ($directory in @('Textures')) {
    $src = Join-Path $projectRoot $directory
    if (Test-Path -LiteralPath $src) {
        $files = @(Get-ChildItem -LiteralPath $src -File)
        if ($files.Count -gt 0) {
            $dest = Join-Path $pluginDir $directory
            New-Item -ItemType Directory -Force -Path $dest | Out-Null
            foreach ($file in $files) { Copy-Item -LiteralPath $file.FullName -Destination $dest }
        }
    }
}
New-Item -ItemType Directory -Force -Path (Join-Path $pluginDir 'Fonts') | Out-Null
foreach ($fontFile in @('RTLC-PixelMono.ttf','OFL.txt')) {
    Copy-Item -LiteralPath (Join-Path $projectRoot ('Fonts\' + $fontFile)) -Destination (Join-Path $pluginDir 'Fonts') -ErrorAction Stop
}
if (Test-Path -LiteralPath (Join-Path $projectRoot 'README.md')) {
    Copy-Item -LiteralPath (Join-Path $projectRoot 'README.md') -Destination $staging
}

# The distributed ZIP is self-contained: player install files + complete original
# localization sources. Never redistribute game assemblies, extracted original art,
# unpublished audit sprites, build output or the legacy VCR Cyrillic test binary.
$sources = Join-Path $staging 'Source'
New-Item -ItemType Directory -Force -Path $sources | Out-Null
foreach ($file in @('RTLC.SixCatsUnder.RussianTranslate.csproj','README.md','.gitignore')) {
    Copy-Item -LiteralPath (Join-Path $projectRoot $file) -Destination $sources -ErrorAction Stop
}
foreach ($subdir in @('src','Translations','Textures','Fonts','docs','tools')) {
    $to = Join-Path $sources $subdir
    New-Item -ItemType Directory -Force -Path $to | Out-Null
    switch ($subdir) {
        'src' { Get-ChildItem (Join-Path $projectRoot 'src') -Filter '*.cs' -File | Copy-Item -Destination $to }
        'Translations' { Get-ChildItem (Join-Path $projectRoot 'Translations') -File | Copy-Item -Destination $to }
        'Textures' { Get-ChildItem (Join-Path $projectRoot 'Textures') -Filter '*.png' -File | Copy-Item -Destination $to }
        'Fonts' { foreach ($file in @('RTLC-PixelMono.ttf','OFL.txt')) { Copy-Item -LiteralPath (Join-Path $projectRoot ('Fonts\' + $file)) -Destination $to } }
        'docs' { Get-ChildItem (Join-Path $projectRoot 'docs') -Filter '*.md' -File | Copy-Item -Destination $to }
        'tools' {
            Get-ChildItem (Join-Path $projectRoot 'tools') -File | Where-Object { $_.Extension -in @('.ps1','.py') } | Copy-Item -Destination $to
            $qa = Join-Path $to 'qa'
            New-Item -ItemType Directory -Force -Path $qa | Out-Null
            Get-ChildItem (Join-Path $projectRoot 'tools\qa') -File | Where-Object { $_.Extension -in @('.cs','.csproj') } | Copy-Item -Destination $qa
        }
    }
}
if (Test-Path -LiteralPath (Join-Path $projectRoot 'LICENSES')) {
    Copy-Item -LiteralPath (Join-Path $projectRoot 'LICENSES') -Destination (Join-Path $staging 'LICENSES') -Recurse
    Copy-Item -LiteralPath (Join-Path $projectRoot 'LICENSES') -Destination (Join-Path $sources 'LICENSES') -Recurse
}

$hashEntries = @(
    Get-ChildItem -LiteralPath $staging -File -Recurse |
        Sort-Object FullName |
        ForEach-Object {
            $relative = [System.IO.Path]::GetRelativePath($staging, $_.FullName).Replace('\', '/')
            $hash = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
            "$hash  $relative"
        }
)
[System.IO.File]::WriteAllText((Join-Path $staging 'SHA256SUMS.txt'),
    (($hashEntries -join "`n") + "`n"), [System.Text.UTF8Encoding]::new($false))

if (Test-Path -LiteralPath $archive) { Remove-Item -LiteralPath $archive -Force }
Compress-Archive -Path (Join-Path $staging '*') -DestinationPath $archive -CompressionLevel Optimal
$zip = [System.IO.Compression.ZipFile]::OpenRead($archive)
try {
    $names = @($zip.Entries | ForEach-Object FullName)
    foreach ($required in @(
        'winhttp.dll',
        'doorstop_config.ini',
        'BepInEx/core/BepInEx.dll',
        'BepInEx/plugins/RTLC.SixCatsUnder.RussianTranslate/RTLC.SixCatsUnder.RussianTranslate.dll',
        'BepInEx/plugins/RTLC.SixCatsUnder.RussianTranslate/ru.tsv',
        'BepInEx/plugins/RTLC.SixCatsUnder.RussianTranslate/Fonts/RTLC-PixelMono.ttf',
        'Source/src/Plugin.cs',
        'Source/src/EmbeddedFontFactory.cs',
        'Source/Translations/ru.tsv',
        'Source/tools/build.ps1',
        'LICENSES/UnityDoorstop-LGPL-2.1.txt',
        'Source/docs/FONT_LICENSE.md',
        'SHA256SUMS.txt'
    )) {
        if ($required -notin $names) { throw "ZIP missing required entry: $required" }
    }
    if ($names -match '(?i)(^|/)(vcr\.ttf|Assembly-CSharp\.dll|QAInspector\.dll|font_departure_source\.zip|research/)') {
        throw 'Public archive contains prohibited original-game, unpublished font or QA-only files.'
    }
    foreach ($entry in $zip.Entries) {
        if ($entry.Length -eq 0) { continue }
        $stream = $entry.Open()
        try {
            $buf = New-Object byte[] 16384
            while ($stream.Read($buf,0,$buf.Length) -gt 0) { }
        }
        finally { $stream.Dispose() }
    }
    Write-Host "ZIP decompression validated: $($names.Count) entries"
}
finally { $zip.Dispose() }

if ($Install) {
    $pluginInstall = Join-Path $GameDir 'BepInEx\plugins\RTLC.SixCatsUnder.RussianTranslate'
    $existingLoader = Join-Path $GameDir 'BepInEx\core\BepInEx.dll'
    if (-not (Test-Path -LiteralPath $existingLoader)) {
        $coreDestination = Join-Path $GameDir 'BepInEx\core'
        New-Item -ItemType Directory -Force -Path $coreDestination | Out-Null
        Copy-Item -Path (Join-Path $staging 'BepInEx\core\*') -Destination $coreDestination -Recurse
        foreach ($loaderFile in @('winhttp.dll', 'doorstop_config.ini')) {
            $dest = Join-Path $GameDir $loaderFile
            if (Test-Path -LiteralPath $dest) { throw "An existing loader file requires a manual compatibility check: $dest" }
            Copy-Item -LiteralPath (Join-Path $staging $loaderFile) -Destination $dest
        }
    }
    New-Item -ItemType Directory -Force -Path $pluginInstall | Out-Null
    $oldVcr = Join-Path $pluginInstall 'Fonts\vcr.ttf'
    if (Test-Path -LiteralPath $oldVcr) { Remove-Item -LiteralPath $oldVcr -Force }
    Copy-Item -Path (Join-Path $pluginDir '*') -Destination $pluginInstall -Recurse -Force
    Write-Host "Installed into: $pluginInstall"
}

$sha = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash
$verifier = Join-Path $projectRoot 'tools\release_verify.py'
if (Test-Path -LiteralPath $verifier) {
    python $verifier $archive
    if ($LASTEXITCODE -ne 0) { throw 'Final release verification failed.' }
}
$size = (Get-Item -LiteralPath $archive).Length
Write-Host "Archive: $archive ($size bytes)"
Write-Host "SHA256: $sha"
