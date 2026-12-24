# PowerShell script to build a distributable exe using PyInstaller
# Usage: run from repository root in an elevated PowerShell:
#   py -m pip install -r requirements.txt
#   .\packaging\build_exe.ps1

param(
    [string]$EntryScript = "launcher.py",
    [string]$DistDir = "dist",
    [string]$BuildDir = "build",
    [switch]$OneFile = $false,
    # Release builds hide the console window (errors go to logs\launcher.log
    # / logs\animation.log and a message box - see launcher.py). Pass
    # -Console for a debug build that keeps a visible console window.
    [switch]$Console = $false,
    # Optional code signing (requires a purchased code-signing certificate).
    # See packaging/README_BUILD.md "Code signing" section for details.
    [string]$CertPath = "",
    [SecureString]$CertPassword = $null,
    [string]$TimestampUrl = "http://timestamp.digicert.com"
)

# Clean previous build artifacts
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $DistDir, $BuildDir, "${EntryScript}.spec"

$pyinstallerArgs = @(
    "--noconfirm",
    "--clean",
    "--add-data", "assets;assets",
    "--add-data", "data;data",
    "--add-data", "static;static",
    "--add-data", ".streamlit/config.toml;.streamlit",
    "--add-data", "streamlit_app.py;.",
    "--add-data", "modules;modules",
    "--add-data", "planner;planner",
    "--add-data", "viz;viz",
    "--add-data", "requirements.txt;.",
    "--add-data", "LICENSE.txt;.",
    "--add-data", "THIRD_PARTY_LICENSES.md;.",
    "--icon", "assets\icon.ico",
    "--version-file", "packaging\version_info.txt",
    # streamlit_app.py is bundled as a plain file, so PyInstaller does not see
    # its imports: name the libraries and follow the local modules.
    "--paths", ".",
    "--collect-submodules", "planner",
    "--collect-submodules", "modules",
    "--collect-submodules", "viz",
    "--collect-all", "streamlit",
    "--collect-all", "altair",
    "--collect-all", "pydeck",
    "--collect-all", "pulp",
    "--copy-metadata", "streamlit",
    "--hidden-import", "pandas",
    "--hidden-import", "PIL"
)

if ($OneFile) {
    $pyinstallerArgs += "--onefile"
}
else {
    $pyinstallerArgs += "--onedir"
}

if ($Console) {
    $pyinstallerArgs += "--console"
}
else {
    $pyinstallerArgs += "--windowed"
}

$pyinstallerArgs += @(
    "--name", "OffShoreMentor",
    $EntryScript
)

# --collect-submodules imports the packages in a separate process that does not
# see the project folder; without this it silently collects nothing.
$oldPythonPath = $env:PYTHONPATH
$env:PYTHONPATH = (Get-Location).Path

# The app cannot write next to itself in Program Files, so the map icons are
# generated now and shipped with the package.
python -c "import modules.visual, sys; sys.exit(0 if modules.visual._ICON_ATLAS_READY else 1)"
if ($LASTEXITCODE -ne 0) { throw "Could not build static/icons.png" }

Write-Host "Running pyinstaller with args: $pyinstallerArgs"
pyinstaller @pyinstallerArgs
$env:PYTHONPATH = $oldPythonPath

Write-Host "Build finished. See the $DistDir folder for output."

if ($CertPath) {
    $signtool = Get-Command signtool.exe -ErrorAction SilentlyContinue
    if (-not $signtool) {
        Write-Warning "signtool.exe not found on PATH (install the Windows SDK). Skipping code signing."
    }
    elseif (-not (Test-Path $CertPath)) {
        Write-Warning "Certificate file not found at '$CertPath'. Skipping code signing."
    }
    else {
        $exePath = Join-Path $DistDir "OffShoreMentor\OffShoreMentor.exe"
        if ($OneFile) {
            $exePath = Join-Path $DistDir "OffShoreMentor.exe"
        }

        $signArgs = @("sign", "/f", $CertPath, "/fd", "SHA256", "/tr", $TimestampUrl, "/td", "SHA256")
        if ($CertPassword) {
            $plainPassword = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
                [Runtime.InteropServices.Marshal]::SecureStringToBSTR($CertPassword)
            )
            $signArgs += @("/p", $plainPassword)
        }
        $signArgs += $exePath

        Write-Host "Signing $exePath ..."
        & $signtool.Source @signArgs
        if ($LASTEXITCODE -ne 0) {
            Write-Warning "Code signing failed (signtool exit code $LASTEXITCODE)."
        }
        else {
            Write-Host "Code signing succeeded."
        }
    }
}
else {
    Write-Host "No -CertPath given: skipping code signing (see packaging/README_BUILD.md)."
}