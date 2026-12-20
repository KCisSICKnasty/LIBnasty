$f = git diff --cached --name-only --diff-filter=ACM 2>$null
if (-not $f) { exit 0 }
$fail = 0
foreach ($p in $f) {
  if ($p.Length -gt 240) { Write-Host "Path over 240 chars: $p"; $fail = 1 }
  if ($p -match '[<>:"|?*]') { Write-Host "Illegal character in path: $p"; $fail = 1 }
  if ($p -match '(?i)\.(ba2|hkx|fuz|psd|esp|esm|esl|nif|dds)$') {
    $attr = git check-attr filter -- $p
    if ($attr -notmatch 'lfs') { Write-Host "Binary staged without Git LFS (repo is allowlist-only; binaries belong outside Git): $p"; $fail = 1 }
  }
}
exit $fail
