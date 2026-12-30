param([string]$Compiler = "$PSScriptRoot\..\build\inno\ISCC.exe")
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
if (!(Test-Path -LiteralPath $Compiler)) {throw 'Specify Inno Setup 6 ISCC.exe with -Compiler'}
if (!(Test-Path isidecli.exe)) {throw 'Build isidecli.exe first, see README.md'}
$companion = Get-Content -Raw -LiteralPath 'posestore.py'
if ($companion -match '(?m)^SHA256 = "([a-f0-9]{64})"') {
    $ipaHash = $Matches[1]
    if ($companion -notmatch '(?m)^VERSION = "([0-9.]+)"') { throw 'Missing PoseStore version' }
    $ipaVersion = $Matches[1]
    if (!(Test-Path -LiteralPath 'PoseStore.ipa')) {
        Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/enricopos9-cpu/PoseStore/releases/download/v$ipaVersion/PoseStore.ipa" -OutFile 'PoseStore.ipa'
    }
    if ((Get-FileHash -LiteralPath 'PoseStore.ipa' -Algorithm SHA256).Hash -ne $ipaHash) {
        throw 'PoseStore.ipa does not match the pinned release'
    }
} elseif (Test-Path -LiteralPath 'PoseStore.ipa') { throw 'Remove unpinned IPA before building' }
$build = Join-Path $PWD 'build'
$hostFiles = Join-Path $build 'host'
New-Item -ItemType Directory -Force $build,$hostFiles | Out-Null
function Get-PoseDependency([string]$Filename,[string]$Uri,[string]$Hash) {
    $out = Join-Path $build $Filename
    if (!(Test-Path -LiteralPath $out)) {
        Invoke-WebRequest -UseBasicParsing -Uri $Uri -OutFile $out
    }
    if ((Get-FileHash -LiteralPath $out -Algorithm SHA256).Hash -ne $Hash) {
        throw "Unexpected SHA256 for $Filename"
    }
}
Get-PoseDependency python.zip 'https://www.python.org/ftp/python/3.14.8/python-3.14.8-embed-amd64.zip' 'A93ABE456AB01BD96D7A085B3CDB6566B3063F4241360D114142FBDB07F0A310'
Get-PoseDependency pip.zip 'https://files.pythonhosted.org/packages/81/58/267b69da183283de67d6f1567dca30b7725f556a5a96451a096e426097e4/pip-26.3.1-py3-none-any.whl' '5A08F47025D7D2502CA1434017098BA9AD26AB253CBFDE8065AA4ACCC0D22AFB'
Get-PoseDependency webview.zip 'https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.4402.50/microsoft.web.webview2.1.0.4402.50.nupkg' 'CE932A5FC2E49A050839434EEC3D31F8FF0B7CB8E2FFCC79CB541B256F4B1F2B'
Expand-Archive "$build\python.zip" "$build\runtime" -Force
Copy-Item "$build\pip.zip" "$build\runtime\pip.zip"
@('python314.zip','.','pip.zip','..\..','import site') | Set-Content -Encoding ascii "$build\runtime\python314._pth"
Expand-Archive "$build\webview.zip" "$build\webview" -Force
Copy-Item "$build\webview\lib\net462\Microsoft.Web.WebView2.Core.dll","$build\webview\lib\net462\Microsoft.Web.WebView2.WinForms.dll","$build\webview\runtimes\win-x64\native\WebView2Loader.dll","$build\webview\LICENSE.txt","$build\webview\NOTICE.txt" $hostFiles
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /platform:x64 /win32icon:pose.ico /out:build\host\PoseDesktop.exe /reference:build\host\Microsoft.Web.WebView2.Core.dll /reference:build\host\Microsoft.Web.WebView2.WinForms.dll Window.cs
if($LASTEXITCODE){throw 'Window build failed'}
& $Compiler /Qp installer\setup.iss
if($LASTEXITCODE){throw 'Installer build failed'}
