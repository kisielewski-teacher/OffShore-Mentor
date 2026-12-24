@echo off
rem ============================================================================
rem  OffShore Mentor - instalator: pobiera projekt z GitHuba, kopiuje go na
rem  komputer i uruchamia uruchom.bat (ktory doinstaluje zaleznosci).
rem  Ponowne uruchomienie = aktualizacja (zachowuje .venv, logs i static).
rem  Pobiera ostatnie wydanie (GitHub Releases, tag vX.Y.Z), nie galaz z praca
rem  w toku.
rem ============================================================================
setlocal EnableExtensions
chcp 65001 >nul
title OffShore Mentor - instalacja

set "REPO=kisielewski-teacher/OffShore-Mentor"
set "DOCEL=%LOCALAPPDATA%\OffShoreMentor"
set "TMP_DIR=%TEMP%\OffShoreMentor_install"
set "ZIP=%TMP_DIR%\projekt.zip"

echo.
echo === OffShore Mentor: instalacja ===
echo Folder docelowy: %DOCEL%
echo.

if exist "%TMP_DIR%" rmdir /s /q "%TMP_DIR%"
mkdir "%TMP_DIR%" || goto :blad

echo [1/3] Pobieranie projektu z GitHuba ...
rem Numer wydania z przekierowania strony, bo API GitHuba ma limit 60 zapytan
rem na godzine na adres IP, a szkola ma jeden adres.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $r=Invoke-WebRequest -UseBasicParsing -Method Head 'https://github.com/%REPO%/releases/latest'; $t=$r.BaseResponse.ResponseUri.AbsoluteUri.Split('/')[-1]; if ($t -cnotmatch '^v[0-9]+\.[0-9]+\.[0-9]+$') { exit 2 }; $t" > "%TMP_DIR%\wersja.txt"
if errorlevel 2 (
    echo BLAD: na GitHubie nie ma jeszcze wydania programu. Popros o nie autora.
    goto :blad
)
if errorlevel 1 goto :blad_pobierania
set /p WERSJA=<"%TMP_DIR%\wersja.txt"
echo       wydanie %WERSJA%
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing 'https://github.com/%REPO%/archive/refs/tags/%WERSJA%.zip' -OutFile '%ZIP%'"
if errorlevel 1 goto :blad_pobierania

echo [2/3] Rozpakowywanie i kopiowanie do %DOCEL% ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath '%ZIP%' -DestinationPath '%TMP_DIR%\src' -Force"
if errorlevel 1 goto :blad
for /d %%D in ("%TMP_DIR%\src\*") do set "SRC=%%D"
if not exist "%SRC%\uruchom.bat" (
    echo BLAD: w pobranym archiwum brak uruchom.bat.
    goto :blad
)
robocopy "%SRC%" "%DOCEL%" /E /XD .venv logs static /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto :blad
if exist "%SRC%\static" if not exist "%DOCEL%\static" robocopy "%SRC%\static" "%DOCEL%\static" /E /NFL /NDL /NJH /NJS /NP >nul
rmdir /s /q "%TMP_DIR%"

echo       tworze skrot na pulpicie ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d=[Environment]::GetFolderPath('Desktop'); $s=(New-Object -ComObject WScript.Shell).CreateShortcut($d+'\OffShore Mentor.lnk'); $s.TargetPath='%DOCEL%\uruchom.bat'; $s.WorkingDirectory='%DOCEL%'; $s.IconLocation='%DOCEL%\assets\icon.ico'; $s.Save()"
if errorlevel 1 echo       (nie udalo sie utworzyc skrotu - uruchamiaj uruchom.bat z folderu instalacji)

echo [3/3] Uruchamianie (instalacja zaleznosci i opcjonalnie mentora AI - kilka GB - przy pierwszym starcie) ...
call "%DOCEL%\uruchom.bat"
exit /b %errorlevel%

:blad_pobierania
echo BLAD: nie udalo sie pobrac projektu. Sprawdz internet; jesli repozytorium
echo jest prywatne, popros autora o dostep lub o publiczny link.

:blad
echo.
echo Instalacja nie powiodla sie.
pause
exit /b 1
