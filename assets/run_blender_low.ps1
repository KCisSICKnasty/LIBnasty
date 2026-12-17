param([Parameter(Mandatory=$true)][string]$Script,[string[]]$ScriptArgs=@())
$log = [IO.Path]::Combine($env:TEMP, 'blender-low-' + [IO.Path]::GetFileNameWithoutExtension($Script) + '.log')
$args = @('--background', '--factory-startup', '--threads', '4', '--python-exit-code', '1', '--python', ('"{0}"' -f $Script))
if ($ScriptArgs.Count) { $args += '--'; $args += @($ScriptArgs | ForEach-Object { '"{0}"' -f $_.Replace('"', '\"') }) }
$p = Start-Process -FilePath 'D:\Blender\blender.exe' -ArgumentList $args -RedirectStandardOutput $log -RedirectStandardError ($log + '.err') -PassThru -WindowStyle Hidden
try { $p.PriorityClass = 'BelowNormal' } catch {}
$p.WaitForExit()
Get-Content $log, ($log + '.err') -ErrorAction SilentlyContinue
if ($p.ExitCode -ne 0) { throw "Blender failed with exit code $($p.ExitCode). See $log" }
