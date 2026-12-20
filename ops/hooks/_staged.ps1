param([string[]]$Ext)
$files = git diff --cached --name-only --diff-filter=ACM 2>$null
if (-not $files) { return @() }
@($files | Where-Object { $e = [IO.Path]::GetExtension($_).ToLower(); $Ext -contains $e })
