# Compiles C# programs together with Sw.cs against the installed SolidWorks. pwsh sw.ps1 OUT.exe My.cs [More.cs]
# Then: OUT.exe args. It uses the running SolidWorks. Set SW_PID to its process id when more than one runs.
param([Parameter(Mandatory)][string]$Out, [Parameter(Mandatory, ValueFromRemainingArguments)][string[]]$Source)
$ErrorActionPreference = 'Stop'
$clsid = [type]::GetTypeFromProgID('SldWorks.Application').GUID.ToString('B')
$exe = (Get-Item "Registry::HKEY_CLASSES_ROOT\CLSID\$clsid\LocalServer32").GetValue('').Trim('"')
$dll = Join-Path (Split-Path $exe) 'api\redist\SolidWorks.Interop.sldworks.dll'
$Out = [IO.Path]::GetFullPath($Out, $PWD.Path)
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" -nologo -platform:x64 "-r:$dll" "-out:$Out" (Join-Path $PSScriptRoot 'Sw.cs') (Convert-Path $Source)
if ($LASTEXITCODE) { exit 1 }
Copy-Item $dll (Split-Path $Out) -Force
