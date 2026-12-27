# Offshore Mentor

Interaktywny symulator logistyki serwisowania morskich farm wiatrowych offshore

**Wypróbuj w przeglądarce, bez instalacji: <https://offshore-mentor.streamlit.app>**
(mentor AI działa tylko w wersji na komputerze; uśpiona strona potrzebuje chwili na uruchomienie).

Aplikacja odwzorowuje realne wyzwania operacyjne: planowanie napraw turbin z uwzględnieniem prognoz pogody, dostępności statków serwisowych (CTV), czasu tranzytu i kosztów operacji. Kontekst – polska energetyka wiatrowa na Bałtyku (cel 18+ GW do 2040 r.).

---

## Funkcje

- Generowanie losowych usterek turbin w wybranej lokalizacji na Bałtyku
- Okna pogodowe losowe albo z rzeczywistych danych z Bałtyku (2023–2025) i planowanie napraw algorytmem zachłannym
- **Porównanie z rozwiązaniem optymalnym** – solver MIP (PuLP/CBC) liczy (near-)optymalny harmonogram tego samego problemu i pokazuje liczbowo, ile heurystyka "traci" w koszcie/liczbie nieobsłużonych usterek
- **Symulacja wielodniowa (rolling horizon)** – usterki napływają w czasie, plan jest przeliczany codziennie na bieżąco; wykresy backlogu i kosztu skumulowanego pokazują, czy flota "nadąża" z naprawami
- Interaktywna mapa pydeck z ikonami turbin i portu bazowego (Ustka)
- Animacja ruchu statku serwisowego: port → turbina → port
- Wykres Gantta z harmonogramem zaplanowanych operacji
- Sześć KPI: naprawy zaplanowane i niezaplanowane, koszt statków, utracona energia [MWh], strata [PLN] przy wybranej cenie energii, koszt razem ze stratą
- Zakładka **Mentor**: przyczyny niezaplanowanych napraw, eksperymenty „zgadnij i sprawdź”, zadania z wyborem floty, quiz i opcjonalny lokalny mentor AI
- Obsługa trybu wysokiego kontrastu
- Wersja desktopowa `.exe` (PyInstaller + Inno Setup)

---

## Wymagania

| Pakiet | Rola |
| --- | --- |
| `streamlit` | Framework interfejsu webowego |
| `pandas` | Przetwarzanie danych tabelarycznych |
| `altair` | Wykresy (pogoda, Gantt, symulacja wielodniowa) |
| `pydeck` | Mapa interaktywna (deck.gl) |
| `pillow` | Generowanie atlasu ikon (wymagane) |
| `pulp` | Solver MIP (CBC) dla rozwiązania optymalnego |

Python **3.11+**, Windows 10/11 / Linux / macOS.

---

## Szybki start

### Instalacja jednym plikiem (Windows): `instaluj.bat`

Pobierz `instaluj.bat` z [ostatniego wydania](https://github.com/kisielewski-teacher/OffShore-Mentor/releases/latest)
i uruchom go dwukrotnym kliknięciem. Pobiera wydanie do `%LOCALAPPDATA%\OffShoreMentor`,
tworzy skrót na pulpicie i uruchamia `uruchom.bat`. Ponowne uruchomienie aktualizuje program.

### Z folderu projektu (Windows): `uruchom.bat`

Dwuklik na `uruchom.bat` sprawdza Pythona 3.11+, tworzy `.venv`, kontroluje pliki
projektu, wersje pakietów z `requirements.txt` i solver CBC, w razie braków
doinstalowuje pakiety, a potem uruchamia aplikację (na wolnym porcie od 8501).
Warianty: `uruchom.bat sprawdz` (tylko kontrola), `uruchom.bat test` (ruff + pytest),
`uruchom.bat bezai` (start bez mentora AI) i `uruchom.bat ai` (ponowna propozycja mentora AI).

#### Mentor AI (lokalny, darmowy)

Przy pierwszym starcie `uruchom.bat` proponuje przygotowanie mentora AI (skrypt
`przygotuj_ai.ps1`): instaluje [Ollama](https://ollama.com) (tylko dla bieżącego
użytkownika, z weryfikacją podpisu) i pobiera model językowy:

| Komputer | Model | Pobieranie |
| --- | --- | --- |
| RAM ≥ 15 GB (komputer „16 GB”) | polski Bielik 11B (`Q4_K_M`), najlepsza jakość, odpowiedź do ok. 1–2 min | ok. 6,7 GB (+ ok. 1,5 GB Ollama) |
| RAM 12–15 GB | polski Bielik 4.5B (`Q8_0`), szybszy, ale częściej myli liczby | ok. 5 GB (+ ok. 1,5 GB Ollama) |
| RAM 8–12 GB | `llama3.2:3b` (słabszy po polsku) | ok. 2 GB |
| RAM < 8 GB lub mało miejsca | AI pominięte, reszta działa | — |

Po 30 sekundach bez odpowiedzi pobieranie rusza samo. Można odmówić (odpowiedź `N`, zmienna `OFFSHORE_BEZ_AI=1` albo `uruchom.bat bezai`):
aplikacja działa wtedy bez mentora AI. Model działa lokalnie, więc pytania uczniów
nie opuszczają komputera.

### Ręcznie

#### 1. Zainstaluj zależności

```powershell
python -m pip install -r requirements.txt
```

#### 2. Uruchom aplikację

```powershell
python -m streamlit run streamlit_app.py
```

Przeglądarka otworzy się automatycznie pod adresem `http://localhost:8501`.

> **Windows:** jeśli `streamlit` nie jest rozpoznawany, używaj zawsze `python -m streamlit run ...`

#### Wirtualne środowisko (zalecane)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```

---

## Testy i symulacje

Projekt ma zestaw testów `pytest` (testy jednostkowe, symulacje Monte Carlo,
testy property-based `hypothesis` oraz smoke test całej aplikacji Streamlit).

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Zakres testów (katalog `tests/`):

| Plik | Zakres |
| --- | --- |
| `test_planner.py` | Algorytm planowania (`planner/plan.py`): odległości, tranzyt, progi pogodowe, limity pracy, harmonogramowanie |
| `test_simulation.py` | Symulacje Monte Carlo i fuzzing `hypothesis` niezmienników harmonogramu |
| `test_optimizer.py` | Solver optymalny (`planner/optimizer.py`) |
| `test_simulate.py` | Symulacja wielodniowa (`planner/simulate.py`) |
| `test_energy.py` | Moc turbin i utracona energia |
| `test_weather.py` | Dane pogodowe i okna |
| `test_mentor.py` | Zakładka „Mentor”: przyczyny, eksperymenty, zadania, quiz |
| `test_ai_mentor.py` | Mentor AI (bez łączenia z siecią) |
| `test_przygotuj_ai.py` | Wybór modelu w `przygotuj_ai.ps1` |
| `test_sprawdz_zaleznosci.py` | Kontrola zależności dla `uruchom.bat` |
| `test_instaluj.py` | `instaluj.bat` pobiera tylko wydania `vX.Y.Z` |
| `test_version.py` | Zgodność numeru wersji |
| `test_formatting.py` | Polski zapis liczb i nazwy kolumn |
| `test_gantt.py` | Wykres Gantta |
| `test_mapview.py` | Kadrowanie mapy |
| `test_visual.py` | Atlas ikon i logika mapowania ikon |
| `test_app_smoke.py` | Cała aplikacja w `streamlit.testing.v1.AppTest` |
| `_helpers.py` | Wspólne asercje niezmienników harmonogramu |

Testy w przeglądarce (dostępność, zrzuty, film) są w katalogu `testy/`.

---

## Uruchomienie jako plik .exe (Windows)

Jeśli korzystasz z wersji spakowanej (`dist/OffShoreMentor/`):

```powershell
OffShoreMentor.exe
```

Aplikacja uruchamia wbudowany serwer Streamlit i otwiera przeglądarkę automatycznie.
Instrukcja budowania pliku wykonywalnego: [packaging/README_BUILD.md](packaging/README_BUILD.md).

---

## Struktura projektu

```text
OffShore/
├── streamlit_app.py        # Punkt wejścia aplikacji
├── instaluj.bat            # Instalator: pobiera ostatnie wydanie
├── uruchom.bat             # Kontrola zależności i start
├── przygotuj_ai.ps1        # Przygotowanie lokalnego mentora AI
├── sprawdz_zaleznosci.py   # Kontrola pakietów, solvera i portu
├── launcher.py             # Uruchamiacz dla wersji .exe
├── requirements*.txt       # Zależności (aplikacja, testy, AI)
│
├── planner/
│   ├── plan.py             # Heurystyka i generatory danych
│   ├── optimizer.py        # Solver optymalny (PuLP/CBC)
│   ├── simulate.py         # Symulacja wielodniowa
│   ├── weather.py          # Pogoda rzeczywista i okna
│   ├── mentor.py           # Zadania, eksperymenty, quiz
│   ├── ai_mentor.py        # Mentor AI
│   ├── formatting.py       # Polski zapis liczb
│   └── mapview.py          # Kadrowanie mapy
│
├── modules/visual.py       # Animacja statku i ikony
├── viz/                    # Wykresy Gantta i pogody
├── data/                   # Dane pogodowe 2023–2025
├── tools/                  # Podręcznik, pobieranie pogody, porównanie modeli
├── tests/                  # Testy pytest
├── testy/                  # Testy w przeglądarce
├── assets/                 # Ikony
└── packaging/              # Budowanie .exe, instalatora i wydań
```

---

## Pełna dokumentacja

Szczegółowa instrukcja obsługi (interfejs, algorytm planowania, pojęcia, rozwiązywanie problemów):
[INSTRUKCJA.md](INSTRUKCJA.md)

Historia zmian i numeracja wersji: [CHANGELOG.md](CHANGELOG.md)
Licencja i informacje o bibliotekach zewnętrznych: [LICENSE.txt](LICENSE.txt), [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)

---

*Projekt zgodny z celami SDG 7 (czysta energia), SDG 9 (innowacje), SDG 13 (działania klimatyczne).*
