# Changelog

Wszystkie znaczące zmiany w projekcie Offshore Mentor są dokumentowane w tym
pliku.

Format oparty na [Keep a Changelog](https://keepachangelog.com/pl/1.0.0/),
a numeracja wersji zgodna z [Semantic Versioning](https://semver.org/lang/pl/)
(`MAJOR.MINOR.PATCH`):

- **MAJOR** — niekompatybilne zmiany (np. inny format zapisanych danych/scenariuszy).
- **MINOR** — nowe funkcje zachowujące kompatybilność wsteczną.
- **PATCH** — poprawki błędów, drobne usprawnienia, bez nowych funkcji.

Numer wersji w tym pliku musi być zsynchronizowany z:
`AppVersion` w [packaging/installer.iss](packaging/installer.iss) oraz
`filevers`/`prodvers`/`FileVersion`/`ProductVersion` w
[packaging/version_info.txt](packaging/version_info.txt).

## [Unreleased]

- Poprawka: `.exe` zbudowany przez `packaging\build_exe.ps1` uruchamia się (brakowało danych pogodowych, plików i metadanych Streamlit, solvera i części bibliotek) i sam otwiera przeglądarkę.
- Poprawka: nieudany start `.exe` pokazuje jeden komunikat, zamiast uruchamiać w kółko kolejne kopie programu.
- Poprawka: aplikacja działa z folderu, w którym nie wolno pisać (np. `Program Files`): logi trafiają wtedy do `%LOCALAPPDATA%\OffShoreMentor\logs`, a ikony mapy są gotowe w paczce.
- Podręcznik ucznia: wszystkie rysunki powstają z danych programu; podpis porównania z solverem zgadza się ze słupkami.
- Pogoda losowa: podniesienie progu fali lub wiatru dokłada okna pogodowe, więc eksperymenty w Mentorze coś zmieniają; wyniki przy progach domyślnych są takie same jak dotąd.
- Instalacja pobiera sprawdzoną wersję `numpy` (2.4.2) zamiast najnowszej.

## [1.1.0] — 2026-12-24

- `instaluj.bat` pobiera ostatnie wydanie (tag `vX.Y.Z`), a nie gałąź `master`.
- Mapa pokazuje port w Ustce i brzeg, a nie tylko turbiny; większe i grubsze ikony.
- Film demonstracyjny `zrzuty/demo.mp4` (odtwarza go `testy/wideo.js`).
- Nowsze pakiety (`streamlit` 1.69, `altair` 6.4, `pydeck` 0.9.4, `pillow` 13 z łatkami bezpieczeństwa); wymagany Python 3.11 lub nowszy.
- Poprawka: przy pogodzie losowej wykres znów pokazuje okna pogodowe.
- Bez modelu AI (np. w wersji online) aplikacja mówi, że mentor AI działa w wersji na komputerze.
- Mentor AI: odpowiedź z liczbą spoza symulacji dostaje ostrzeżenie; model dostaje dokładniejszy opis
  kosztu i utraconej energii (z podziałem na naprawy zaplanowane i niezaplanowane); przy Bieliku widać autorów i licencję. Nowy skrypt
  `tools/porownaj_modele.py` mierzy czas i błędne liczby.
- Wykres „Pogoda i okna pogodowe” z progami Hs i wiatru oraz źródłem danych.
- Pogoda rzeczywista z lat 2023–2025; do produkcji energii służy wiatr na 100 m, do progów bezpieczeństwa nadal 10 m.

- Tabele, dymki i legenda wykresów mają polskie nazwy kolumn; puste pola pokazują „—” zamiast `None`.
- Cała aplikacja pokazuje liczby po polsku (`1 318 000`, `1,5 m`): wskaźniki, opisy, tabele, wykresy, suwaki progów i dane dla mentora AI.
### Tryb „Mentor”

- Trzy zadania z celem: wybór floty dla stałego scenariusza, z oceną i podpowiedzią.
- Quiz z 5 pytaniami o heurystykę i solver, z wyjaśnieniami.
- Lepsza dostępność: ciemniejsze przyciski (kontrast WCAG AA), cele dotykowe 44 px, widoczny fokus.
- Test dostępności `testy/dostepnosc.js`.
- Czytnik ekranu: strona ma język polski, wynik celu i numery pytań są podane słowami, kwoty bez przecinków, bez angielskich odnośników przy nagłówkach.

### Model utraconej energii

- Turbiny mają różną moc (8, 10, 12 lub 15 MW).
- Produkcja zależy od wiatru w każdej godzinie przestoju (krzywa mocy), a nie od stałego współczynnika 0,45.
- Nowy suwak ceny energii oraz wskaźniki „Strata energii” i „Koszt + strata”.
- Solver optymalny uwzględnia wartość utraconej energii; porównanie z heurystyką pokazuje MWh i PLN.
- Koszt statku to jedna stawka za każdy dzień pracy, a nie za każdą operację.
- Jeden zespół pracuje najwyżej 12 h w każdych 24 h; statek z dwoma zespołami całą dobę.
- Załoga jednego zespołu ma 11 h nieprzerwanego odpoczynku; krótsza przerwa nie przerywa zmiany (najwyżej 13 h od początku do końca).
- Jeden zespół w każdym tygodniu pracuje najwyżej 48 h i ma 35 h wolnego bez przerwy.
- Statek z dwoma zespołami pracuje najwyżej 96 h w tygodniu.
- Solver przy dużym modelu poprawia plan heurystyki częściami, więc częściej znajduje tańszy plan w limicie czasu.
- Awaria solvera CBC zostawia plan heurystyki zamiast wyniku „brak rozwiązania”.
- Testy uruchamiają się równolegle (`pytest-xdist`).
- Źródła dla domyślnej ceny energii (aukcja offshore URE, grudzień 2025), krzywej mocy i przeliczenia wiatru.
- Porównanie z solverem nie pokazuje strzałki, gdy wartość się nie zmienia.
- Nowe zrzuty ekranu; skrypt `testy/zrzuty.js`.
- Usunięty przełącznik „Dzień pracy = 8h”.
- Nowe wydanie podręcznika ucznia, budowane skryptem `tools/podrecznik.py`.
- Domyślna liczba usterek to 40 (było 30), żeby w domyślnym scenariuszu było co analizować.
- Poprawka: statek może wykonać kilka napraw po kolei w jednym oknie pogodowym (wcześniej operacja zaczynała się tylko na początku okna albo w godzinie zgłoszenia).
- Poprawka: wynik solvera z poprzedniej symulacji nie zostaje na ekranie po uruchomieniu nowej.

### Zmienione
- Przygotowanie projektu do sprzedaży: usunięto z repozytorium archiwalne
  materiały konkursowe (`Readme/`, `Readme_texts/`, prezentację), dodano
  `LICENSE.txt` (licencja własnościowa) i `THIRD_PARTY_LICENSES.md` (audyt
  licencji zależności pod kątem dystrybucji closed-source).
- Dodano ikonę aplikacji (`assets/icon.ico`) oraz osadzone metadane wersji
  Windows w pliku .exe (`packaging/version_info.txt`).
- Przypięto dokładne wersje zależności w `requirements.txt` /
  `requirements-dev.txt` dla powtarzalnych buildów; przeniesiono `ruff` do
  zależności deweloperskich.
- Wyłączono domyślną telemetrię Streamlit (`gatherUsageStats = false`).

## [1.0.0] — pierwsze wydanie

### Dodane
- Generowanie losowych usterek turbin w wybranej lokalizacji na Bałtyku.
- Generowanie okien pogodowych (Hs, prędkość wiatru) i planowanie napraw
  algorytmem zachłannym.
- Solver MIP (PuLP/CBC) liczący (near-)optymalny harmonogram do porównania
  z heurystyką zachłanną.
- Symulacja wielodniowa (rolling horizon) z wykresami backlogu i kosztu
  skumulowanego.
- Interaktywna mapa pydeck (ikony turbin, port bazowy Ustka) i animacja
  ruchu statku serwisowego.
- Wykres Gantta harmonogramu operacji, KPI (zaplanowane/niezaplanowane
  naprawy, szacowany koszt PLN), tryb wysokiego kontrastu.
- Wersja desktopowa `.exe` (PyInstaller + Inno Setup).
- Zestaw testów `pytest` (jednostkowe, Monte Carlo, property-based
  `hypothesis`, smoke test aplikacji Streamlit).
