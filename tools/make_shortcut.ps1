# Create the no-console launcher shortcut for the current ChemLab release.
#   powershell -ExecutionPolicy Bypass -File tools\make_shortcut.ps1
#   powershell ... -File tools\make_shortcut.ps1 -StartMenu
param(
    [string]$ProjectDir = (Split-Path -Parent $PSScriptRoot),
    [switch]$StartMenu
)

$ErrorActionPreference = "Stop"

$python = (Get-Command python -ErrorAction Stop).Source
$pythonw = Join-Path (Split-Path $python) "pythonw.exe"
if (-not (Test-Path $pythonw)) { throw "pythonw.exe not found next to $python" }

$launcher = Join-Path $ProjectDir "chemlab_launcher.pyw"
$icon = Join-Path $ProjectDir "assets\chemlab.ico"
if (-not (Test-Path $launcher)) { throw "launcher not found: $launcher" }

function New-LauncherShortcut([string]$Folder) {
    $link = Join-Path $Folder "ChemLab Studio.lnk"
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($link)
    $shortcut.TargetPath = $pythonw
    $shortcut.Arguments = '"' + $launcher + '"'
    $shortcut.WorkingDirectory = $ProjectDir
    if (Test-Path $icon) { $shortcut.IconLocation = "$icon,0" }
    $shortcut.Description = "ChemLab v7.1.1 - current 2D chemistry lab simulator"
    $shortcut.WindowStyle = 1
    $shortcut.Save()
    return $link
}

$desktop = [Environment]::GetFolderPath("Desktop")
Write-Output ("created: " + (New-LauncherShortcut $desktop))

$repoShortcuts = Join-Path $ProjectDir "shortcuts"
New-Item -ItemType Directory -Force -Path $repoShortcuts | Out-Null
Write-Output ("created repo copy: " + (New-LauncherShortcut $repoShortcuts))

if ($StartMenu) {
    $programs = Join-Path ([Environment]::GetFolderPath("Programs")) "ChemLab"
    New-Item -ItemType Directory -Force -Path $programs | Out-Null
    Write-Output ("created: " + (New-LauncherShortcut $programs))
}

Write-Output ("target: " + $pythonw)
Write-Output ("args:   " + $launcher)
