param(
  [Parameter(Mandatory=$true)]
  [string]$InputFile,
  [Parameter()]
  [string]$OutputFile = "",
  [Parameter()]
  [string]$ConfigFile = "",
  [Parameter()]
  [string]$ToolDir = "F:\Claude\Tools\MarkdownToNexusModsBBCode 2506 0.1.1 2026-10-26T20-12Z LQe3vfE94"
)

if (-not (Test-Path -LiteralPath $InputFile)) {
  Write-Error "Input Markdown file not found: $InputFile"
  exit 1
}

$pandoc = Get-Command pandoc -ErrorAction SilentlyContinue
if (-not $pandoc) {
  Write-Error "pandoc not found on PATH. Install pandoc or use https://github.com/KCisSICKnasty/Converter.MarkdownToBBCode"
  exit 2
}

$runner = Join-Path $ToolDir "MarkdownToNexusModsBBCode.ps1"
if (-not (Test-Path -LiteralPath $runner)) {
  Write-Error "Tool script not found: $runner"
  exit 3
}

$resolvedIn = (Resolve-Path -LiteralPath $InputFile).Path
$resolvedOut = if ($OutputFile) { $OutputFile } else { [System.IO.Path]::ChangeExtension($resolvedIn, ".bbcode.txt") }

Push-Location -LiteralPath $ToolDir
try {
  $params = @{
    InputFile = $resolvedIn
    OutputFile = $resolvedOut
  }
  if ($ConfigFile -and (Test-Path -LiteralPath $ConfigFile)) {
    $params.ConfigFile = (Resolve-Path -LiteralPath $ConfigFile).Path
  }
  & $runner @params
  exit $LASTEXITCODE
} finally {
  Pop-Location
}
