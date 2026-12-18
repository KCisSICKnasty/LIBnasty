param([Parameter(Mandatory=$true)][string]$Pkg,[Parameter(Mandatory=$true)][string]$Zip)
$sz = if ($env:LIBNASTY_7ZIP) { $env:LIBNASTY_7ZIP } elseif (Get-Command 7z.exe -ErrorAction SilentlyContinue) { (Get-Command 7z.exe).Source } elseif ($env:ProgramFiles -and (Test-Path (Join-Path $env:ProgramFiles '7-Zip\7z.exe'))) { Join-Path $env:ProgramFiles '7-Zip\7z.exe' } else { throw 'Set LIBNASTY_7ZIP or install 7-Zip on PATH' }
if (Test-Path $Zip) { Remove-Item $Zip -Force }
New-Item -ItemType Directory (Split-Path $Zip) -Force | Out-Null
Push-Location $Pkg
try {
    & $sz a -tzip -mx=9 -mm=Deflate -mfb=258 -mpass=15 $Zip '*' '-xr!*.ba2' '-xr!*.dds' '-xr!ModuleConfig.vortex.xml' | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "7z deflate pass failed $LASTEXITCODE" }
    $stored = Get-ChildItem -Recurse -File -Include *.ba2,*.dds | ForEach-Object { Resolve-Path -Relative $_.FullName }
    if ($stored) {
        $list = Join-Path $env:TEMP ('zipstore-' + [guid]::NewGuid() + '.txt')
        $stored | ForEach-Object { $_.TrimStart('.','\') } | Set-Content $list -Encoding utf8
        & $sz a -tzip -mx=0 $Zip "@$list" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "7z store pass failed $LASTEXITCODE" }
        Remove-Item $list
    }
    & $sz t $Zip | Select-String 'Everything is Ok|Files:|Errors'
} finally { Pop-Location }
(Get-FileHash $Zip).Hash
