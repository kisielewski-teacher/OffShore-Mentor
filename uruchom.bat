@echo off
rem ============================================================================
rem  OffShore Mentor - uruchomienie calego projektu jednym kliknieciem.
rem
rem  Co robi:
rem    1. znajduje Pythona 3.10+ (launcher "py" lub "python")
rem    2. tworzy wirtualne srodowisko .venv (jesli go nie ma lub jest uszkodzone)
rem    3. sprawdza: pliki projektu, wersje pakietow z requirements.txt,
rem       solver CBC (pulp), importy modulow, zapis do static/ i logs/
rem    4. jesli brakuje pakietow - doinstalowuje je (pip) i sprawdza ponownie
rem    5. sprawdza, czy port nie jest zajety, i uruchamia aplikacje Streamlit
rem
rem  Uzycie:
rem    uruchom.bat           - sprawdzenie zaleznosci i start aplikacji
rem    uruchom.bat test      - sprawdzenie zaleznosci i testy (pytest + ruff)
rem    uruchom.bat sprawdz   - tylko sprawdzenie zaleznosci, bez startu
rem    uruchom.bat bezai     - start bez przygotowania mentora AI (Ollama + model)
rem    uruchom.bat ai        - ponownie proponuje mentora AI (kasuje wczesniejsze "nie")
rem
rem  Mentor AI (opcjonalny, lokalny i darmowy): przy pierwszym starcie skrypt
rem  przygotuj_ai.ps1 instaluje Ollame i pobiera model (kilka GB). Mozna go pominac
rem  (odpowiedz N, zmienna OFFSHORE_BEZ_AI=1 albo "uruchom.bat bezai").
rem ============================================================================
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
title OffShore Mentor

set "TRYB=%~1"
set "PORT=8501"
set "PY_START="
set "VENV_PY=%~dp0.venv\Scripts\python.exe"

echo.
echo === OffShore Mentor: sprawdzanie srodowiska ===
echo.

rem --- 1. Python 3.10+ ---------------------------------------------------------
echo [1/5] Szukam Pythona 3.10+ ...
call :znajdz_pythona
if not defined PY_START (
    call :instaluj_pythona
    call :znajdz_pythona
)
if not defined PY_START (
    echo.
    echo BLAD: nie znaleziono 64-bitowego Pythona w wersji 3.10 - 3.14 i nie udalo sie
    echo zainstalowac go automatycznie. Zainstaluj recznie Python 3.12 64-bit:
    echo https://www.python.org/downloads/windows/
    echo Przy instalacji zaznacz "Add python.exe to PATH", a potem uruchom ten plik ponownie.
    echo ^(Za nowy Python, np. 3.15, lub wersja 32-bitowa nie maja gotowych pakietow.^)
    goto :koniec_blad
)
echo       znaleziono: %PY_START%

rem --- 2. Wirtualne srodowisko -------------------------------------------------
echo [2/5] Wirtualne srodowisko .venv ...
if exist "%VENV_PY%" (
    "%VENV_PY%" -c "import sys; sys.exit(0 if (3, 10) <= sys.version_info[:2] <= (3, 14) and sys.maxsize > 2**32 else 1)" >nul 2>&1
    if errorlevel 1 (
        echo       .venv jest uszkodzone lub ma za stary Python - tworze od nowa
        rmdir /s /q ".venv"
    )
)
if not exist "%VENV_PY%" (
    echo       tworze .venv ...
    %PY_START% -m venv .venv
    if errorlevel 1 (
        echo BLAD: nie udalo sie utworzyc wirtualnego srodowiska.
        goto :koniec_blad
    )
    if not exist "%VENV_PY%" (
        echo BLAD: nie udalo sie utworzyc wirtualnego srodowiska.
        goto :koniec_blad
    )
)
echo       OK

rem --- 3. Kontrola zaleznosci --------------------------------------------------
echo [3/5] Kontrola plikow projektu i zaleznosci ...
"%VENV_PY%" sprawdz_zaleznosci.py
set "WYNIK=%ERRORLEVEL%"
if "%WYNIK%"=="2" (
    echo.
    echo BLAD: powyzszych problemow nie da sie naprawic automatycznie.
    goto :koniec_blad
)

rem --- 4. Doinstalowanie brakujacych pakietow ---------------------------------
if "%WYNIK%"=="1" (
    echo [4/5] Instaluje brakujace pakiety z requirements.txt ^(wymaga internetu^) ...
    "%VENV_PY%" -m pip install --disable-pip-version-check --only-binary :all: -r requirements.txt
    if errorlevel 1 (
        echo.
        echo BLAD: instalacja pakietow nie powiodla sie. Sprawdz internet oraz to, czy
        echo masz 64-bitowego Pythona 3.10 - 3.14 ^(zalecany 3.12^). Wersja uzyta tutaj:
        "%VENV_PY%" -c "import sys,platform; print(sys.version); print(platform.architecture()[0])"
        goto :koniec_blad
    )
    echo       ponowna kontrola ...
    "%VENV_PY%" sprawdz_zaleznosci.py
    if errorlevel 1 (
        echo.
        echo BLAD: po instalacji nadal sa problemy ^(patrz wyzej^).
        goto :koniec_blad
    )
) else (
    echo [4/5] Wszystkie pakiety na miejscu - instalacja niepotrzebna.
)

if /i "%TRYB%"=="sprawdz" (
    echo.
    echo Sprawdzenie zakonczone powodzeniem.
    goto :koniec_ok
)

rem --- Tryb testowy ------------------------------------------------------------
if /i "%TRYB%"=="test" (
    echo.
    echo === Testy ===
    "%VENV_PY%" -m pip install --disable-pip-version-check -q -r requirements-dev.txt
    if errorlevel 1 (
        echo BLAD: nie udalo sie zainstalowac narzedzi testowych.
        goto :koniec_blad
    )
    "%VENV_PY%" -m ruff check .
    if errorlevel 1 goto :koniec_blad
    "%VENV_PY%" -m pytest -q
    if errorlevel 1 goto :koniec_blad
    echo.
    echo Wszystkie testy przeszly.
    goto :koniec_ok
)

rem --- Mentor AI (opcjonalny; nigdy nie blokuje startu aplikacji) ---------------
if /i "%TRYB%"=="ai" if exist ".ai_pominiete" del ".ai_pominiete" >nul 2>&1
if /i "%TRYB%"=="bezai" goto :po_ai
if defined OFFSHORE_BEZ_AI goto :po_ai
if exist ".ai_pominiete" (
    echo [AI] Mentor AI pominiety wczesniej - wlaczysz go poleceniem: uruchom.bat ai
    goto :po_ai
)
call :przygotuj_ai
:po_ai

rem --- 5. Start aplikacji ------------------------------------------------------
echo [5/5] Uruchamiam aplikacje ...
rem Port 8501 bywa zajety przez inne aplikacje Streamlit - wybieramy pierwszy wolny
rem (prawdziwa proba zajecia portu, a nie czytanie netstat).
set "PORT_START=%PORT%"
set "PORT="
for /f %%P in ('"%VENV_PY%" sprawdz_zaleznosci.py --wolny-port %PORT_START% 8520') do set "PORT=%%P"
if not defined PORT (
    echo BLAD: porty %PORT_START%-8520 sa zajete. Zamknij inne aplikacje Streamlit.
    goto :koniec_blad
)
if not "%PORT%"=="%PORT_START%" echo       port %PORT_START% jest zajety przez inny program - uzywam %PORT%
echo.
echo Aplikacja wystartuje pod adresem http://localhost:%PORT%
echo Aby ja zatrzymac, zamknij to okno lub nacisnij Ctrl+C.
echo.
"%VENV_PY%" -m streamlit run streamlit_app.py --server.port %PORT%
if errorlevel 1 (
    echo.
    echo BLAD: aplikacja zakonczyla sie z bledem.
    goto :koniec_blad
)
goto :koniec_ok

rem ============================================================================
:znajdz_pythona
rem Szukamy 64-bitowego Pythona 3.10-3.14 (dla nowszych/32-bitowych brak gotowych pakietow).
for %%C in ("py -3.12" "py -3.13" "py -3.11" "py -3.14" "py -3.10" "py -3" "python") do (
    rem Nowy menedzer "py" zwraca kod 0 nawet gdy wersji nie ma - dlatego sprawdzamy wypisane "OK".
    for /f "usebackq delims=" %%R in (`%%~C -c "import sys; print('OK' if (3, 10) <= sys.version_info[:2] <= (3, 14) and sys.maxsize > 2**32 else 'NO')" 2^>nul`) do (
        if "%%R"=="OK" (
            set "PY_START=%%~C"
            goto :eof
        )
    )
)
goto :eof

:przygotuj_ai
rem Plan: przygotuj_ai.ps1 -Plan zwraca 0 = gotowe, 10 = trzeba pobrac, 20 = za slaby komputer.
echo [AI] Sprawdzam mentora AI ^(Ollama + model, dziala lokalnie i za darmo^) ...
set "AI_PLAN=%TEMP%\offshore_ai_plan.txt"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0przygotuj_ai.ps1" -Plan > "%AI_PLAN%" 2>&1
set "AI_KOD=%ERRORLEVEL%"
findstr /v /b /c:"MODEL=" /c:"ROZMIAR_GB=" "%AI_PLAN%"
if not "%AI_KOD%"=="10" (
    del "%AI_PLAN%" >nul 2>&1
    goto :eof
)
set "AI_ROZMIAR="
for /f "tokens=2 delims==" %%S in ('findstr /b "ROZMIAR_GB=" "%AI_PLAN%"') do set "AI_ROZMIAR=%%S"
del "%AI_PLAN%" >nul 2>&1
echo.
echo       Mentor AI wymaga pobrania ok. %AI_ROZMIAR% GB ^(jednorazowo; potrzebny internet^).
echo       Aplikacja dziala tez bez niego. Za 30 s pobieranie rozpocznie sie samo.
choice /C TN /T 30 /D T /M "      Pobrac teraz (T) czy pominac (N)"
if errorlevel 2 (
    echo pominiete> ".ai_pominiete"
    echo       pominieto - wlaczysz mentora AI poleceniem: uruchom.bat ai
    goto :eof
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0przygotuj_ai.ps1" -Wykonaj
if errorlevel 1 echo       ^(mentor AI niedostepny - sprobuj ponownie pozniej: uruchom.bat ai^)
goto :eof

:instaluj_pythona
rem Automatyczna instalacja Pythona 3.12 (tylko dla biezacego uzytkownika, bez uprawnien administratora).
echo       brak pasujacego Pythona - pobieram i instaluje Python 3.12 ^(kilka minut^) ...
set "PY_EXE=%TEMP%\python-3.12.10-amd64.exe"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe' -OutFile '%PY_EXE%'; $s=Get-AuthenticodeSignature '%PY_EXE%'; if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'Python Software Foundation') { Remove-Item '%PY_EXE%' -Force; exit 1 }"
if errorlevel 1 (
    echo       nie udalo sie pobrac lub zweryfikowac instalatora Pythona.
    goto :eof
)
start /wait "" "%PY_EXE%" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=0 Include_test=0 Include_doc=0 Shortcuts=0
del "%PY_EXE%" >nul 2>&1
set "PATH=%LOCALAPPDATA%\Programs\Python\Python312;%LOCALAPPDATA%\Programs\Python\Python312\Scripts;%PATH%"
goto :eof

:koniec_blad
echo.
pause
endlocal
exit /b 1

:koniec_ok
endlocal
exit /b 0
