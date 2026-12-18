param(
    [string]$Mod = "",
    [switch]$All,
    [switch]$Approved,
    [switch]$Regenerate
)
$ErrorActionPreference = "Stop"
$WorkspaceRoot = if ($env:LIBNASTY_WORKSPACE_ROOT) { $env:LIBNASTY_WORKSPACE_ROOT } else { Split-Path -Parent (Split-Path -Parent $PSScriptRoot) }
$py = if ($env:LIBNASTY_TOOLS_PYTHON) { $env:LIBNASTY_TOOLS_PYTHON } else { Join-Path $WorkspaceRoot "_Tools\venv\Scripts\python.exe" }
$hpy = if ($env:LIBNASTY_HARNESS_PYTHON) { $env:LIBNASTY_HARNESS_PYTHON } else { Join-Path $WorkspaceRoot "headlessharness\venv\Scripts\python.exe" }
$man = Join-Path $WorkspaceRoot "_Tools\smoketest\smoketest-manifest.json"
if ($Regenerate -or -not (Test-Path $man)) { & $py -I (Join-Path $PSScriptRoot "gen_smoketest_manifest.py"); if ($LASTEXITCODE) { exit $LASTEXITCODE } }
$m = Get-Content $man -Raw | ConvertFrom-Json
$names = if ($All -or -not $Mod) { $m.mods.PSObject.Properties.Name } else { @($Mod) }
foreach ($n in $names) {
    $e = $m.mods.$n
    if (-not $e) { Write-Error "No manifest entry for '$n'"; exit 2 }
    if ($e.steps.Count) { $e.steps | ForEach-Object { "  {0,-22} find_form {1}" -f $n, $_.spec } } else { "  {0,-22} SKIP {1}" -f $n, $e.skip }
}
if (-not $Approved) {
    Write-Host "Plan only. Nothing launched. Re-run with -Approved once KC has OK'd a game session and Fallout 4 is running with the harness at the main menu (Audio wheel finished)."
    exit 0
}
$argsList = @((Join-Path $PSScriptRoot "smoketest_run.py"))
if (-not $All -and $Mod) { $argsList += $Mod }
& $hpy @argsList
exit $LASTEXITCODE
