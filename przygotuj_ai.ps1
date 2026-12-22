# OffShore Mentor - przygotowanie lokalnego mentora AI (Ollama + model).
#
# Wywolywany z uruchom.bat. NIGDY nie przerywa uruchamiania aplikacji: aplikacja dziala
# tez bez AI. Plik jest celowo ASCII (Windows PowerShell 5.1 bez BOM psuje polskie znaki).
#
#   -Plan     sprawdza stan i wypisuje, co trzeba zrobic. Kody wyjscia:
#               0  = AI gotowe (Ollama dziala, model jest) albo nie ma czego robic
#               10 = trzeba pobrac Ollame i/lub model (rozmiar w linii "ROZMIAR_GB=")
#               20 = komputer za slaby (RAM/dysk) - AI pominiete
#   -Wykonaj  instaluje Ollame (jesli brak) i pobiera model. Kod 0 = sukces, 1 = blad.
#
# Parametry Override* sluza testom (symulacja sprzetu bez ruszania systemu).
param(
    [switch]$Plan,
    [switch]$Wykonaj,
    [double]$OverrideRamGB = -1,
    [double]$OverrideFreeGB = -1,
    [string]$OverrideOllamaPath = $null,
    [string]$OverrideModels = $null
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch {}

$BASE_URL = if ($env:OLLAMA_BASE_URL) { $env:OLLAMA_BASE_URL.TrimEnd('/') } else { 'http://127.0.0.1:11434' }
$INSTALLER_URL = 'https://ollama.com/download/OllamaSetup.exe'
$INSTALLER_GB = 1.5
$MODEL_BIELIK11 = 'hf.co/speakleash/Bielik-11B-v3.0-Instruct-GGUF:Q4_K_M'  # polski, najlepszy, ok. 6,7 GB
$MODEL_BIELIK11_GB = 6.7
$MODEL_BIELIK = 'hf.co/speakleash/Bielik-4.5B-v3.0-Instruct-GGUF:Q8_0'  # polski model, ok. 5 GB
$MODEL_BIELIK_GB = 5.1
$MODEL_LITE = 'llama3.2:3b'  # lekki, ok. 2 GB (slabszy po polsku)
$MODEL_LITE_GB = 2.0

function Get-RamGB {
    if ($OverrideRamGB -ge 0) { return $OverrideRamGB }
    return [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
}

function Get-FreeGB {
    if ($OverrideFreeGB -ge 0) { return $OverrideFreeGB }
    $drive = (Get-Item $env:LOCALAPPDATA).PSDrive
    return [math]::Round($drive.Free / 1GB, 1)
}

function Find-Ollama {
    if ($OverrideOllamaPath -ne $null -and $OverrideOllamaPath -ne '') {
        if ($OverrideOllamaPath -eq 'none') { return $null }
        return $OverrideOllamaPath
    }
    $cmd = Get-Command ollama -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $p = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
    if (Test-Path $p) { return $p }
    return $null
}

function Get-ServerModels {
    # Zwraca liste nazw modeli z dzialajacego serwera albo $null, gdy serwer nie odpowiada.
    try {
        $r = Invoke-RestMethod -Uri "$BASE_URL/api/tags" -TimeoutSec 3
        return @($r.models | ForEach-Object { $_.name })
    } catch { return $null }
}

function Start-OllamaServer($ollama) {
    $names = Get-ServerModels
    if ($null -ne $names) { return $true }
    Write-Host '       uruchamiam serwer Ollama ...'
    Start-Process -FilePath $ollama -ArgumentList 'serve' -WindowStyle Hidden | Out-Null
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Seconds 1
        if ($null -ne (Get-ServerModels)) { return $true }
    }
    return $false
}

function Test-HasChatModel($names) {
    foreach ($n in $names) {
        if ($n -notmatch 'embed|bge|nomic') { return $true }
    }
    return $false
}

function Select-Model($ram) {
    # komputer z 16 GB zglasza ok. 15,x GB (czesc zajmuje grafika), stad prog 15
    if ($ram -ge 15) { return @{ Name = $MODEL_BIELIK11; GB = $MODEL_BIELIK11_GB } }
    if ($ram -ge 12) { return @{ Name = $MODEL_BIELIK; GB = $MODEL_BIELIK_GB } }
    if ($ram -ge 8) { return @{ Name = $MODEL_LITE; GB = $MODEL_LITE_GB } }
    return $null
}

function Get-State {
    $ram = Get-RamGB
    $free = Get-FreeGB
    $ollama = Find-Ollama
    $models = $null
    if ($OverrideModels -ne $null -and $OverrideModels -ne '') {
        $models = if ($OverrideModels -eq 'none') { @() } else { @($OverrideModels -split ',') }
    } elseif ($ollama) {
        # Ollama jest zainstalowana: upewnij sie, ze serwer dziala, i dopiero wtedy czytaj modele
        if (Start-OllamaServer $ollama) { $models = Get-ServerModels }
    }
    return @{ Ram = $ram; Free = $free; Ollama = $ollama; Models = $models }
}

function Invoke-Plan {
    $st = Get-State
    Write-Host ("       RAM: {0} GB, wolne miejsce: {1} GB" -f $st.Ram, $st.Free)
    if ($st.Ollama -and ($null -ne $st.Models) -and (Test-HasChatModel $st.Models)) {
        Write-Host '       mentor AI gotowy (Ollama + model).'
        exit 0
    }
    $model = Select-Model $st.Ram
    if ($null -eq $model) {
        Write-Host '       za malo pamieci RAM (potrzeba min. 8 GB) - mentor AI pominiety, reszta dziala normalnie.'
        exit 20
    }
    $installer = if ($st.Ollama) { 0 } else { $INSTALLER_GB }
    $need = [math]::Round($model.GB + $installer + 2, 1)
    if ($st.Free -lt $need) {
        Write-Host ("       za malo miejsca na dysku (potrzeba ok. {0} GB) - mentor AI pominiety." -f $need)
        exit 20
    }
    Write-Host ("MODEL={0}" -f $model.Name)
    $inv = [Globalization.CultureInfo]::InvariantCulture
    Write-Host ("ROZMIAR_GB=" + ($model.GB + $installer).ToString($inv))
    exit 10
}

function Install-Ollama {
    $exe = Join-Path $env:TEMP 'OllamaSetup.exe'
    Write-Host '       pobieram instalator Ollama (ok. 1,5 GB) ...'
    Invoke-WebRequest -UseBasicParsing -Uri $INSTALLER_URL -OutFile $exe
    $sig = Get-AuthenticodeSignature $exe
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Ollama Inc') {
        Remove-Item $exe -Force -ErrorAction SilentlyContinue
        throw 'Podpis instalatora Ollama jest nieprawidlowy - przerywam.'
    }
    Write-Host '       instaluje Ollame (tylko dla biezacego uzytkownika) ...'
    Start-Process -FilePath $exe -ArgumentList '/SILENT', '/NORESTART', '/SP-' -Wait
    Remove-Item $exe -Force -ErrorAction SilentlyContinue
}

function Invoke-Wykonaj {
    $st = Get-State
    $ollama = $st.Ollama
    if (-not $ollama) {
        Install-Ollama
        $ollama = Find-Ollama
        if (-not $ollama) { throw 'Po instalacji nie znaleziono ollama.exe.' }
    }
    if (-not (Start-OllamaServer $ollama)) { throw 'Serwer Ollama nie wystartowal.' }
    $names = Get-ServerModels
    if (-not (Test-HasChatModel $names)) {
        $model = Select-Model $st.Ram
        if ($null -eq $model) { throw 'Za malo pamieci RAM na model AI.' }
        Write-Host ("       pobieram model {0} (ok. {1} GB, moze potrwac kilkanascie minut) ..." -f $model.Name, $model.GB)
        & $ollama pull $model.Name
        if ($LASTEXITCODE -ne 0) { throw 'Pobieranie modelu nie powiodlo sie.' }
    }
    Write-Host '       mentor AI skonfigurowany.'
}

try {
    if ($Wykonaj) { Invoke-Wykonaj; exit 0 }
    Invoke-Plan  # konczy sie przez exit z kodem 0/10/20
} catch {
    Write-Host ("       mentor AI: blad - {0}" -f $_.Exception.Message)
    Write-Host '       aplikacja uruchomi sie bez mentora AI (mozna sprobowac ponownie pozniej).'
    exit 1
}
