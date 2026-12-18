param([Parameter(Mandatory=$true)][string]$Script,[string[]]$ScriptArgs=@())
$log = [IO.Path]::Combine($env:TEMP, 'blender-low-' + [IO.Path]::GetFileNameWithoutExtension($Script) + '.log')
$args = @('--background', '--factory-startup', '--threads', '4', '--python-exit-code', '1', '--python', ('"{0}"' -f $Script))
if ($ScriptArgs.Count) { $args += '--'; $args += @($ScriptArgs | ForEach-Object { '"{0}"' -f $_.Replace('"', '\"') }) }
$blender = if ($env:LIBNASTY_BLENDER) { $env:LIBNASTY_BLENDER } elseif (Get-Command blender.exe -ErrorAction SilentlyContinue) { (Get-Command blender.exe).Source } else { throw 'Set LIBNASTY_BLENDER or add blender.exe to PATH' }
$p = Start-Process -FilePath $blender -ArgumentList $args -RedirectStandardOutput $log -RedirectStandardError ($log + '.err') -PassThru -WindowStyle Hidden
try { $p.PriorityClass = 'BelowNormal' } catch {}
$p.WaitForExit()
Get-Content $log, ($log + '.err') -ErrorAction SilentlyContinue
if ($p.ExitCode -ne 0) { throw "Blender failed with exit code $($p.ExitCode). See $log" }
