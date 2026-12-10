# Install the Jetsons on a Windows PC, bring it up to date, and start it.
#
#   powershell -ExecutionPolicy Bypass -File update.ps1 -Root <folder> [-NoLaunch]
#
# Everything lands inside <folder> and nothing else on the PC is touched:
#   app\      the game's code, the newest commit of the main branch on GitHub
#   bin\      uv, which fetches Python 3.13 and the Python packages
#   python\   that Python
#   godot\    Godot, which draws the game's screen
#   state\    what is installed, so the next run only fetches what changed
# The installer (jetsons.iss) puts this file and Jetsons.cmd in <folder>. Jetsons.cmd runs the copy in
# app\tools\install once there is one, so this file updates with the game.
# Written for Windows PowerShell 5.1, which every Windows 10 and 11 PC has.
param(
    [string]$Root = $PSScriptRoot,
    [switch]$NoLaunch
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"        # the progress bar makes downloads many times slower
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Repo = "davidvanderburgh/homebrew-pinball"
$Game = "jetsons"
# Pinned downloads: the exact file, checked against its SHA-256 before it is used.
$Uv = @{ Url = "https://github.com/astral-sh/uv/releases/download/0.13.13/uv-x86_64-pc-windows-msvc.zip"
         Sha = "b656d0fee47bfac6d2656743c74131b248aaadcfa7359fa0b0c05b07d8ed576a" }
$Godot = @{ Url = "https://github.com/godotengine/godot/releases/download/4.7.2-stable/Godot_v4.7.2-stable_win64.exe.zip"
            Sha = "731980f9608d61333e5baf54a2ef17210acc7a538446c0cb9969f002aca1e953"
            Exe = "Godot_v4.7.2-stable_win64.exe" }

$Root = (Resolve-Path $Root).Path
$App = Join-Path $Root "app"
$State = Join-Path $Root "state"
$Bin = Join-Path $Root "bin"
$Tmp = Join-Path $State "tmp"
New-Item -ItemType Directory -Force $State, $Bin | Out-Null

function Say($text) { Write-Host $text }

function Read-State($name) {
    $path = Join-Path $State $name
    if (Test-Path $path) { return (Get-Content $path -Raw).Trim() }
    return ""
}

function Write-State($name, $value) {
    Set-Content -Path (Join-Path $State $name) -Value $value -Encoding ascii
}

function Get-Pinned($what, $name) {
    # Download one pinned zip and return its path, or stop if it is not the file we expect.
    New-Item -ItemType Directory -Force $Tmp | Out-Null
    $zip = Join-Path $Tmp $name
    Invoke-WebRequest -Uri $what.Url -OutFile $zip -UseBasicParsing
    $got = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
    if ($got -ne $what.Sha) {
        Remove-Item $zip -Force
        throw "$name did not download correctly (its checksum is wrong). Try again."
    }
    return $zip
}

function Expand-Zip($zip, $dest) {
    New-Item -ItemType Directory -Force $dest | Out-Null
    $tar = Join-Path $env:SystemRoot "System32\tar.exe"       # much faster than Expand-Archive on big zips
    if (Test-Path $tar) {
        & $tar -xf $zip -C $dest
        if ($LASTEXITCODE -eq 0) { return }
    }
    Expand-Archive -Path $zip -DestinationPath $dest -Force
}

function Update-Code {
    # Bring app\ to the newest commit on GitHub. Returns $true if the code changed.
    $have = Read-State "sha"
    try {
        $want = (Invoke-RestMethod -Uri "https://api.github.com/repos/$Repo/commits/main" -TimeoutSec 10 `
                 -Headers @{ Accept = "application/vnd.github.sha"; "User-Agent" = "jetsons-updater" }).Trim()
    } catch {
        if ($have) { Say "Could not reach GitHub to check for updates. Starting the version already here."; return $false }
        throw "Could not reach GitHub. Check the internet connection and try again."
    }
    if ($want -eq $have -and (Test-Path $App)) {
        Say ("The game is up to date (version " + $have.Substring(0, 7) + ").")
        return $false
    }
    if ($have) { Say ("Updating the game to version " + $want.Substring(0, 7) + "...") }
    else { Say ("Downloading the game (version " + $want.Substring(0, 7) + ")...") }

    Remove-Item $Tmp -Recurse -Force -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force $Tmp | Out-Null
    $zip = Join-Path $Tmp "code.zip"
    Invoke-WebRequest -Uri "https://github.com/$Repo/archive/$want.zip" -OutFile $zip -UseBasicParsing
    $out = Join-Path $Tmp "code"
    Expand-Zip $zip $out
    $src = (Get-ChildItem $out -Directory | Select-Object -First 1).FullName

    # Files the last version had and this one does not go away. Nothing else in app\ is touched:
    # the clips and sounds, the Python folder and the game's saved scores are not part of the download.
    $new = @(Get-ChildItem $src -Recurse -File | ForEach-Object { $_.FullName.Substring($src.Length + 1) })
    $listPath = Join-Path $State "files.txt"
    if (Test-Path $listPath) {
        $keep = New-Object "System.Collections.Generic.HashSet[string]" ([StringComparer]::OrdinalIgnoreCase)
        foreach ($f in $new) { [void]$keep.Add($f) }
        foreach ($f in (Get-Content $listPath)) {
            if ($f -and -not $keep.Contains($f)) {
                Remove-Item (Join-Path $App $f) -Force -ErrorAction SilentlyContinue
            }
        }
    }
    New-Item -ItemType Directory -Force $App | Out-Null
    & robocopy $src $App /E /NFL /NDL /NJH /NJS /NP /R:2 /W:1 | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "Could not copy the new version into place. Close the game if it is running and try again." }
    Set-Content -Path $listPath -Value $new -Encoding utf8
    Write-State "sha" $want
    return $true
}

function Install-Tools {
    $uvExe = Join-Path $Bin "uv.exe"
    if (-not (Test-Path $uvExe) -or (Read-State "uv") -ne $Uv.Sha) {
        Say "Downloading the Python installer (uv)..."
        $zip = Get-Pinned $Uv "uv.zip"
        Expand-Zip $zip $Bin
        Write-State "uv" $Uv.Sha
    }
    $godotDir = Join-Path $Root "godot"
    if (-not (Test-Path (Join-Path $godotDir $Godot.Exe)) -or (Read-State "godot") -ne $Godot.Sha) {
        Say "Downloading Godot, which draws the game's screen (86 MB)..."
        $zip = Get-Pinned $Godot "godot.zip"
        Remove-Item $godotDir -Recurse -Force -ErrorAction SilentlyContinue
        Expand-Zip $zip $godotDir
        Write-State "godot" $Godot.Sha
    }
}

function Install-Python {
    # The game's own Python and its packages, redone only when requirements.txt changes.
    $env:UV_PYTHON_INSTALL_DIR = Join-Path $Root "python"
    $env:UV_CACHE_DIR = Join-Path $Root "uv-cache"
    $env:UV_NO_PROGRESS = "1"
    $uvExe = Join-Path $Bin "uv.exe"
    $venv = Join-Path $App ".venv"
    $py = Join-Path $venv "Scripts\python.exe"
    $req = Join-Path $App "requirements.txt"
    $want = (Get-FileHash $req -Algorithm SHA256).Hash
    if ((Test-Path $py) -and (Read-State "requirements") -eq $want) { return }
    if (-not (Test-Path $py)) {
        Say "Installing Python 3.13 for the game..."
        & $uvExe venv --quiet --python 3.13 --managed-python $venv
        if ($LASTEXITCODE -ne 0) { throw "Could not install Python." }
    }
    Say "Installing the pinball framework..."
    & $uvExe pip install --quiet --python $py -r $req
    if ($LASTEXITCODE -ne 0) { throw "Could not install the pinball framework." }
    Write-State "requirements" $want
}

function Install-Addon {
    $py = Join-Path $App ".venv\Scripts\python.exe"
    & $py (Join-Path $App "tools\setup_gmc.py") | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Could not fetch the display add-on." }
}

function Install-Media {
    # The cartoon clips and sounds are sent privately as jetsons-media.zip. Left in Downloads or in
    # this folder, the newest one is unpacked into the game once.
    $dest = Join-Path $App "machines\$Game"
    $places = @($Root)
    try { $places += (New-Object -ComObject Shell.Application).NameSpace("shell:Downloads").Self.Path } catch { }
    $zip = $places | Where-Object { $_ -and (Test-Path $_) } |
        ForEach-Object { Get-ChildItem $_ -Filter "jetsons-media*.zip" -File -ErrorAction SilentlyContinue } |
        Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1
    if ($zip) {
        $stamp = "{0}|{1}|{2}" -f $zip.Name, $zip.Length, $zip.LastWriteTimeUtc.Ticks
        if ((Read-State "media") -ne $stamp) {
            Say ("Unpacking the clips and sounds from " + $zip.FullName + "...")
            Expand-Zip $zip.FullName $dest
            Write-State "media" $stamp
        }
    }
    if (-not (Test-Path (Join-Path $dest "clips"))) {
        Say ""
        Say "No clips or sounds yet: the TV screen stays dark and the game is silent."
        Say "Download jetsons-media.zip from the link David sent and leave it in your Downloads folder."
        Say "The next start unpacks it."
        Say ""
    }
}

function Import-Art {
    # Godot needs two passes over a project it has never seen before its add-on loads cleanly.
    # The game's start does one, so the first install does one here.
    $project = Join-Path $App "machines\$Game"
    if (Test-Path (Join-Path $project ".godot\imported")) { return }
    Say "Getting the game's pictures ready..."
    New-Item -ItemType Directory -Force $Tmp | Out-Null
    Start-Process -FilePath (Join-Path $Root ("godot\" + $Godot.Exe)) -Wait -WindowStyle Hidden `
        -ArgumentList "--headless", "--import", "--path", ('"' + $project + '"') `
        -RedirectStandardOutput (Join-Path $Tmp "import.out") -RedirectStandardError (Join-Path $Tmp "import.err")
}

try {
    $changed = Update-Code
    Install-Tools
    Install-Python
    Install-Addon
    Install-Media
    Import-Art
} catch {
    Say ""
    Say ("Stopped: " + $_.Exception.Message)
    $ready = (Test-Path (Join-Path $App ".venv\Scripts\python.exe")) -and (Test-Path (Join-Path $Root ("godot\" + $Godot.Exe)))
    if (-not $ready) { exit 1 }
    Say "Starting the version already here."
}
Remove-Item $Tmp -Recurse -Force -ErrorAction SilentlyContinue

if ($NoLaunch) { Say "Ready."; exit 0 }

Say "Starting the game. Close the game's window to end it."
$env:GODOT = Join-Path $Root ("godot\" + $Godot.Exe)
Set-Location $App
& (Join-Path $App ".venv\Scripts\python.exe") "tools\dev.py" $Game
exit 0
