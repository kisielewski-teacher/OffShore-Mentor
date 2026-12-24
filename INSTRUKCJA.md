# Instrukcja obsługi – Offshore Mentor

Symulator planowania serwisowania farm wiatrowych offshore

---

## Spis treści

1. [Opis aplikacji](#1-opis-aplikacji)
2. [Wymagania systemowe](#2-wymagania-systemowe)
3. [Instalacja](#3-instalacja)
4. [Uruchomienie](#4-uruchomienie)
5. [Interfejs użytkownika](#5-interfejs-użytkownika)
6. [Kluczowe pojęcia](#6-kluczowe-pojęcia)
7. [Algorytm planowania](#7-algorytm-planowania)
8. [Struktura projektu](#8-struktura-projektu)
9. [Testy](#9-testy)
10. [Rozwiązywanie problemów](#10-rozwiązywanie-problemów)

---

## 1. Opis aplikacji

**Offshore Mentor** to interaktywny symulator logistyki serwisowania morskich farm wiatrowych. Aplikacja odwzorowuje realne wyzwania operacyjne: planowanie napraw turbin z uwzględnieniem prognoz pogody, dostępności statków serwisowych, czasu tranzytu i kosztów operacji.

### Co robi aplikacja

Aplikacja ma trzy zakładki: **Symulacja jednorazowa**, **Symulacja wielodniowa** i **🎓 Mentor** (nauka na własnym wyniku, opisana w rozdziale 5).

W zakładce **Symulacja jednorazowa**:

- Generuje losowe usterki turbin w wybranej lokalizacji na Bałtyku
- Generuje okna pogodowe (okresy, gdy warunki morskie pozwalają na pracę)
- Planuje naprawy – przydziela statki do usterek zgodnie z priorytetami i dostępnymi oknami (algorytm zachłanny)
- Wyświetla wyniki na mapie interaktywnej, wykresie Gantta i w tabeli
- Animuje ruch statku serwisowego na trasie port → turbina → port
- Na żądanie liczy **rozwiązanie optymalne** (solver MIP PuLP/CBC) i porównuje je z heurystyką pod względem kosztu i liczby niezaplanowanych usterek

W zakładce **Symulacja wielodniowa**:

- Symuluje napływ usterek dzień po dniu na zadanym horyzoncie (rolling horizon)
- Codziennie przelicza plan na podstawie nierozwiązanego backlogu
- Pokazuje, czy flota „nadąża" z naprawami (backlog się stabilizuje) czy nie (backlog rośnie bez końca)
- Wyświetla wykresy backlogu w czasie, nowych vs. rozwiązanych usterek, kosztu skumulowanego oraz harmonogram zrealizowanych napraw

### Kontekst

Polska planuje rozbudowę morskiej energetyki wiatrowej do **18+ GW do 2040 r.** Porty Ustka, Łeba i Gdynia będą bazami serwisowymi dla tych instalacji. Aplikacja uczy planowania operacji w warunkach realnych ograniczeń: zmiennej pogody, kosztów dobowych statków i priorytetów awarii.

---

## 2. Wymagania systemowe

| Wymaganie | Minimalna wersja |
| --- | --- |
| Python | 3.11 lub nowszy |
| System operacyjny | Windows 10/11, Linux, macOS |
| RAM | 512 MB |
| Połączenie internetowe | Wymagane tylko przy pierwszym uruchomieniu (pobieranie kafelków mapy) |

---

## 3. Instalacja

### Windows: jeden plik `instaluj.bat` (zalecane)

1. Pobierz `instaluj.bat` ze strony [ostatniego wydania](https://github.com/kisielewski-teacher/OffShore-Mentor/releases/latest) (albo od nauczyciela).
2. Uruchom go dwukrotnym kliknięciem.

Instalator pobiera ostatnie wydanie programu do folderu `%LOCALAPPDATA%\OffShoreMentor`, tworzy na pulpicie skrót **OffShore Mentor** i uruchamia `uruchom.bat`, który w razie potrzeby instaluje Pythona 3.12 i biblioteki. Uprawnienia administratora nie są potrzebne.

**Aktualizacja:** uruchom `instaluj.bat` jeszcze raz. Foldery `.venv`, `logs` i `static` zostają.

### Windows: `uruchom.bat` (masz już folder z programem)

`uruchom.bat` szuka 64-bitowego Pythona 3.11–3.14 (gdy go brak, instaluje 3.12), tworzy środowisko `.venv`, sprawdza pliki programu, pakiety i solver CBC, doinstalowuje braki i uruchamia aplikację.

| Polecenie | Co robi |
| --- | --- |
| `uruchom.bat` | sprawdzenie zależności i start aplikacji |
| `uruchom.bat bezai` | start bez przygotowywania mentora AI |
| `uruchom.bat ai` | ponownie proponuje pobranie mentora AI (po wcześniejszej odmowie) |
| `uruchom.bat sprawdz` | tylko kontrola zależności, bez startu |
| `uruchom.bat test` | kontrola zależności i testy (`ruff` i `pytest`) |

### Mentor AI (opcjonalny, lokalny i darmowy)

Przy pierwszym starcie `uruchom.bat` proponuje przygotowanie mentora AI (skrypt `przygotuj_ai.ps1`): instaluje program [Ollama](https://ollama.com) tylko dla bieżącego użytkownika, po sprawdzeniu podpisu, i pobiera model językowy.

> **Uwaga:** po 30 sekundach bez odpowiedzi pobieranie (kilka GB) rusza samo. Na limitowanym łączu naciśnij `N`.

| Pamięć RAM | Model | Pobieranie (bez Ollamy, ok. 1,5 GB) |
| --- | --- | --- |
| od 15 GB (komputer „16 GB”) | polski Bielik 11B | ok. 6,7 GB |
| od 12 GB | polski Bielik 4.5B | ok. 5 GB |
| od 8 GB | `llama3.2:3b` (słabszy po polsku) | ok. 2 GB |
| poniżej 8 GB lub za mało miejsca na dysku | mentor AI pominięty | — |

Bez mentora AI reszta aplikacji działa w pełni. Można go pominąć odpowiedzią `N`, poleceniem `uruchom.bat bezai` albo zmienną środowiskową `OFFSHORE_BEZ_AI=1`.

### Instalacja ręczna (Windows, Linux, macOS)

Zainstaluj Pythona 3.11–3.14 (na Windows zaznacz **"Add python.exe to PATH"**), a w folderze programu:

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

Na Linux i macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

| Pakiet | Rola |
| --- | --- |
| `streamlit` | Framework interfejsu webowego |
| `pandas` | Przetwarzanie danych tabelarycznych |
| `altair` | Wykresy (pogoda, Gantt, symulacja wielodniowa) |
| `pydeck` | Mapa interaktywna (deck.gl) |
| `pillow` | Atlas ikon na mapie |
| `pulp` | Solver MIP (CBC) dla rozwiązania optymalnego |

> Do testów (patrz [9. Testy](#9-testy)) doinstaluj `requirements-dev.txt`.

---

## 4. Uruchomienie

Po instalacji przez `instaluj.bat` wystarczy skrót **OffShore Mentor** na pulpicie. W folderze programu można też kliknąć `uruchom.bat`. Aplikacja wybiera pierwszy wolny port od 8501 i pokazuje adres w oknie konsoli. Zamknięcie tego okna zatrzymuje program.

Ręcznie (przy aktywnym środowisku `.venv`):

```powershell
python -m streamlit run streamlit_app.py
```

Przeglądarka otworzy się pod adresem `http://localhost:8501`. Jeśli nie otworzy się sama, wklej adres ręcznie.

### Uruchomienie jako plik wykonywalny (Windows)

W wersji spakowanej przez PyInstaller (`dist/OffShoreMentor/`) uruchom:

```powershell
OffShoreMentor.exe
```

Aplikacja uruchomi wbudowany serwer Streamlit i otworzy przeglądarkę.

---

## 5. Interfejs użytkownika

### Panel parametrów (górna sekcja)

| Parametr | Zakres (domyślnie) | Opis |
| --- | --- | --- |
| **Liczba usterek** | 10–80 (40) | Usterki w symulacji jednorazowej |
| **Próg Hs [m]** | 0,5–3,0 (1,5) | Maksymalna wysokość fali znaczącej |
| **Próg wiatru [m/s]** | 5–20 (15) | Maksymalna prędkość wiatru |
| **Pogoda** | losowa lub miesiąc 2023–2025 (losowa) | Skąd biorą się okna pogodowe, patrz niżej |
| **Tryb wysoki kontrast** | tak/nie (tak) | Wyraźniejsza mapa, np. na projektorze |
| **Szybkość animacji [kl/s]** | 1–20 (8) | Tempo animacji statku |
| **Cena energii [PLN/MWh]** | 200–1000 (500) | Wycena utraconej energii |
| **Start symulacji** | przycisk | Układa plan i pokazuje wyniki |

Po zmianie liczby usterek, progów lub pogody kliknij **Start symulacji** jeszcze raz. Cena energii przelicza kwoty od razu; porównanie z solverem trzeba uruchomić ponownie. Progi, pogoda i cena obowiązują też w symulacji wielodniowej.

#### Pogoda losowa i rzeczywista

- **Losowa (syntetyczna)** – okna pogodowe są generowane; wszystkie mają Hs do 1,4 m i wiatr do 14 m/s, więc podnoszenie progów ponad domyślne nic nie zmienia.
- **Rzeczywista: miesiąc rok** – godzinowe dane Hs i wiatru z Bałtyku z lat 2023–2025 ([Open-Meteo](https://open-meteo.com/), reanaliza ERA5, CC BY 4.0). Okno powstaje, gdy fala i wiatr na 10 m są jednocześnie poniżej progów. Do liczenia produkcji energii służy wiatr na 100 m. To wartości z modelu w siatce ok. 5 km, nie pomiar z boi.

### Zakładki

| Zakładka | Zawartość |
| --- | --- |
| **Symulacja jednorazowa** | KPI, pogoda i okna, mapa, animacja, Gantt, tabela, porównanie z solverem |
| **Symulacja wielodniowa** | Usterki napływają dzień po dniu, plan jest przeliczany na bieżąco |
| **🎓 Mentor** | Analiza wyniku, eksperymenty, mentor AI, zadania, quiz i słowniczek |

---

### Zakładka: Symulacja jednorazowa – Sekcja KPI

Po uruchomieniu symulacji pojawia się sześć wskaźników:

| Wskaźnik | Znaczenie |
| --- | --- |
| **Zaplanowane naprawy** | Usterki z przydzielonym statkiem i terminem |
| **Niezaplanowane** | Usterki, których nie udało się zmieścić |
| **Szac. koszt [PLN]** | Stawka dobowa za każdy dzień pracy statku, bez względu na liczbę napraw |
| **Utracona energia [MWh]** | Prąd niewyprodukowany od zgłoszenia usterki do końca naprawy (moc turbiny 8–15 MW i krzywa mocy przy wietrze w danej godzinie); niezaplanowane liczone do końca 14 dni |
| **Strata energii [PLN]** | Utracona energia × cena energii |
| **Koszt + strata [PLN]** | Łączny rachunek: statki i niesprzedany prąd |

Limity pracy załóg: jeden zespół pracuje najwyżej 12 h w każdych 24 h i ma 11 h nieprzerwanego odpoczynku, w tygodniu najwyżej 48 h i 35 h wolnego bez przerwy. Statek z dwoma zespołami może pracować całą dobę, najwyżej 96 h w tygodniu.

---

### Pogoda i okna pogodowe

Wykres pokazuje okna, w których statek może pracować (zielone pasy). Przy pogodzie rzeczywistej widać też przebieg fali i wiatru oraz progi (czerwone linie).

---

### Mapa turbin i portu bazowego

Mapa pokazuje ikony turbin z usterkami, port bazowy w Ustce i brzeg Bałtyku. Czerwone kółko to wybrana turbina.

Lista **„Wybierz turbinę do trasy port → turbina”** wskazuje usterkę. Pod mapą widać odległość [km], czas tranzytu pierwszego statku z floty [h] i status pogodowy.

---

### Animacja ruchu statku

1. Kliknij **▶️ Start animacji** – statek rusza z portu do wybranej turbiny i z powrotem.
2. Kliknij **⏹️ Stop animacji**, żeby go zatrzymać wcześniej.

Tempo ustawia suwak **Szybkość animacji**.

---

### Harmonogram napraw – wykres Gantta

- **Oś X** – czas w godzinach od początku horyzontu
- **Oś Y** – identyfikator usterki (F001, F002 …)
- **Kolor belki** – przydzielony statek
- **Długość belki** – tranzyt, naprawa i powrót

Po najechaniu na belkę widać usterkę, turbinę, statek, godzinę startu i końca, koszt, priorytet, odległość i czas tranzytu.

---

### Tabela harmonogramu

Wszystkie usterki z wynikami planowania i mocą turbiny. Koszt dnia pracy statku jest wpisany przy pierwszej naprawie tego dnia (kolejne mają 0). Usterki bez statku mają „—” w polach terminu i statku oraz uwagę `niezaplanowane (brak okna/zasobu)`.

---

### Porównanie z rozwiązaniem optymalnym

Przycisk **„Porównaj z rozwiązaniem optymalnym (PuLP)”** uruchamia solver MIP (PuLP/CBC) na tych samych usterkach, oknach i statkach.

- Przycisk jest **wyłączony**, gdy usterek jest więcej niż 40.
- Solver ma limit 8 s obliczeń (z budową modelu trwa to dłużej); gdy go nie zmieści, oddaje najlepsze znalezione rozwiązanie.
- Przy dużym modelu zaczyna od planu heurystyki i poprawia go częściami (jeden statek, dwa statki, potem jeden tydzień). Wtedy nie dowodzi optimum.
- Najpierw maksymalizuje liczbę pilnych napraw, dopiero potem minimalizuje koszt statków razem ze stratą energii. Operacje zaczyna co 2 godziny (lub tam, gdzie heurystyka), więc „optimum” dotyczy tej siatki.

Wyniki solvera (ze zmianą względem heurystyki):

| Wskaźnik | Znaczenie |
| --- | --- |
| **Koszt (heurystyka)** i **Koszt (optymalny)** | Koszt statków w obu planach |
| **Niezaplanowane (optymalny)** | Usterki bez przydziału |
| **Utracona energia (optymalny)** | MWh niewyprodukowane |
| **Strata energii (optymalny)** | Utracona energia × cena |
| **Koszt + strata (optymalny)** | Łączny rachunek |

Wyższy koszt statków przy mniejszej sumie to normalne: więcej napraw kosztuje, ale ratuje prąd.

| Status | Znaczenie |
| --- | --- |
| ✅ optimum dowiedzione | Najlepsze rozwiązanie w przyjętym modelu |
| ⏱️ najlepsze znalezione (limit czasu) | Solver nie zdążył dowieść optimum |
| ⛔ brak rozwiązania | Problem niewykonalny dla podanych ograniczeń |
| ⛔ brak wykonalnych kombinacji | Żadna operacja nie mieści się w oknach |

Obok statusu widać czas obliczeń i liczbę rozważonych kandydatów.

---

### Zakładka: Symulacja wielodniowa

Usterki napływają w czasie na cały horyzont, a plan jest przeliczany codziennie dla nierozwiązanego backlogu. Widać, czy flota „nadąża”, czy backlog rośnie bez końca.

#### Parametry symulacji wielodniowej

| Parametr | Zakres (domyślnie) | Opis |
| --- | --- | --- |
| **Liczba dni symulacji** | 7–30 (14) | Długość horyzontu |
| **Liczba usterek (cały horyzont)** | 20–300 (100) | Ile usterek napłynie |
| **Liczba statków w flocie** | 1–6 (3) | Rozmiar floty CTV |

Przycisk **„Uruchom symulację wielodniową”** startuje obliczenia; pasek postępu pokazuje dzień.

#### Wyniki

| Element | Opis |
| --- | --- |
| **KPI** | Rozwiązane naprawy, backlog na koniec, łączny koszt, utracona energia i jej wartość |
| **Backlog w czasie** | Usterki w kolejce na koniec każdego dnia |
| **Nowe vs. rozwiązane usterki per dzień** | Napływ i tempo napraw |
| **Koszt skumulowany** | Narastający koszt |
| **Harmonogram zrealizowanych napraw (Gantt)** | Tylko naprawy faktycznie zrealizowane |
| **Dziennik symulacji** | Dzień po dniu: nowe, rozwiązane, backlog, koszt |

> Symulacja wielodniowa używa tylko heurystyki – liczenie solverem każdego dnia trwałoby zbyt długo.

---

### Zakładka: Mentor

Części 1–3 analizują ostatni wynik, więc wymagają wcześniejszego **Start symulacji**. Zadania i quiz działają od razu.

1. **Dlaczego niektóre naprawy się nie udały?** – przyczyny (np. brak okna pogodowego, okna za krótkie, statki zajęte, operacja za długa dla załogi), wskazówka i wyjaśnienie dla każdej usterki.
2. **Najpierw zgadnij, potem sprawdź** – wybierz zmianę (próg Hs o 0,5 m w górę lub w dół, próg wiatru o 3 m/s w górę albo dodatkowy statek), zgadnij wynik i kliknij **„Sprawdź moją odpowiedź”**. Eksperymenty z łagodniejszymi progami rób na pogodzie rzeczywistej.
3. **Zapytaj mentora AI** – pytanie o własną symulację; mentor odpowiada wyjaśnieniem i pytaniem naprowadzającym. Lokalny model może odpowiadać 1–2 minuty i może się mylić. Gdy poda liczbę, której nie ma w symulacji, program dopisuje ostrzeżenie.
4. **Zadania z celem: wybierz flotę** – trzy zadania w stałym scenariuszu (40 usterek, 14 dni, Hs ≤ 1,5 m, wiatr ≤ 15 m/s). Wybierasz po 0–2 statki każdego typu i sprawdzasz, czy spełniasz cel.
5. **Quiz: heurystyka i solver** – 5 pytań z wyjaśnieniami.

Na dole zakładki jest **Słowniczek**.

> **Prywatność:** lokalna Ollama nie wysyła nic poza komputer. Jeśli ktoś skonfigurował usługę zewnętrzną (zmienna `HF_TOKEN` dla Hugging Face albo `ANTHROPIC_API_KEY` z pakietem z `requirements-ai.txt`), trafiają do niej pytanie i liczby z symulacji. Nie wpisuj danych osobowych.

---

## 6. Kluczowe pojęcia

### Usterka (Fault)

Zdarzenie serwisowe na turbinie. Parametry:

| Pole | Opis |
| --- | --- |
| Usterka | Unikalny identyfikator (np. F001) |
| Turbina | Identyfikator turbiny (np. T001) |
| Godzina zgłoszenia | Od startu horyzontu [h] |
| Czas naprawy | Szacowany czas pracy na miejscu [h] |
| Priorytet | 1 (najwyższy) – 3 (najniższy) |
| Położenie | Współrzędne geograficzne turbiny |

### Okno pogodowe (Weather Window)

Przedział czasu, w którym warunki morskie są bezpieczne dla operacji serwisowych.

| Pole | Opis |
| --- | --- |
| Okno pogodowe | Identyfikator okna (np. W001) |
| Początek i koniec | Godziny od startu horyzontu [h] |
| Hs | Wysokość fali znaczącej [m] |
| Wiatr | Prędkość wiatru [m/s] |

Okno jest **sprzyjające**, gdy `hs_m ≤ Próg Hs` i `wind_ms ≤ Próg wiatru`.

### Statek serwisowy (CTV – Crew Transfer Vessel)

Domyślna flota zawiera 3 statki o różnych parametrach:

| Statek | Prędkość | Zesp. | Koszt dobowy |
| --- | --- | --- | --- |
| Baltic Hawk | 12 kn | 2 | 45 000 PLN |
| North Star | 10 kn | 1 | 32 000 PLN |
| Sea Falcon | 14 kn | 2 | 58 000 PLN |

W zakładce **Symulacja wielodniowa** flotę można powiększyć do 6 statków – dodatkowe jednostki (np. „Baltic Hawk II") powielają parametry powyższych trzech wzorców.

### Tranzyt

Czas przejazdu portu do turbiny obliczany wzorem haversine (odległość sferyczna) podzielony przez prędkość statku. Pełna operacja = tranzyt + naprawa + powrót.

### Wysokość fali znaczącej (Hs)

Statystyczna miara stanu morza: średnia z jednej trzeciej najwyższych fal. Standardowy próg dla operacji CTV to **Hs ≤ 1,5 m**.

### Backlog

Zbiór usterek jeszcze nieprzydzielonych do żadnego statku/okna. W symulacji jednorazowej to po prostu usterki z pustym `start` w tabeli harmonogramu. W symulacji wielodniowej backlog kumuluje się i jest przeliczany na nowo każdego dnia – jego wielkość na koniec horyzontu pokazuje, czy flota nadąża z naprawami.

### Rozwiązanie optymalne (solver MIP)

Alternatywa dla heurystyki zachłannej: ten sam problem (usterki, okna, statki) zamodelowany jako zadanie programowania całkowitoliczbowego (MIP) i rozwiązany solverem PuLP/CBC. W przeciwieństwie do heurystyki, która przydziela pierwsze pasujące okno/statek, solver przeszukuje wszystkie wykonalne kombinacje i minimalizuje łączny koszt oraz ważoną priorytetem liczbę niezaplanowanych usterek jednocześnie.

---

## 7. Algorytm planowania

### 7.1 Heurystyka zachłanna (`planner/plan.py`)

Domyślne planowanie (obie zakładki) odbywa się metodą zachłanną (greedy heuristic):

1. **Sortowanie usterek** według priorytetu (1 → 3), a następnie czasu zgłoszenia.
2. Dla każdej usterki – iteracja po oknach pogodowych (od najwcześniejszego).
3. Dla każdego okna – iteracja po statkach.
4. Sprawdzenie **warunków feasibility**:
   - Okno spełnia progi Hs i wiatru
   - Operacja (tranzyt + naprawa + powrót) mieści się w oknie
   - Statek jest wolny (żaden jego slot nie jest zajęty)
5. Jeśli wszystkie warunki spełnione → przydziel statek i zajmij sloty.
6. Usterki bez możliwości przydziału → oznaczone jako niezaplanowane.

**Koszt operacji** = `ceil(czas_operacji / godziny_dnia_pracy) × koszt_dobowy_statku`

### 7.2 Solver optymalny (`planner/optimizer.py`)

Używany po kliknięciu **„Porównaj z rozwiązaniem optymalnym”** w zakładce jednorazowej:

1. Zbudowanie zbioru wszystkich wykonalnych trójek (usterka, okno, statek) – ta sama arytmetyka tranzytu/kosztu co w heurystyce, ale bez zatrzymania na pierwszym dopasowaniu.
2. Sformułowanie zadania MIP: zmienne binarne wyboru każdej trójki, ograniczenia braku nakładania się slotów statku oraz przydziału co najwyżej jednej trójki na usterkę.
3. Minimalizacja funkcji celu: koszt operacji + kara za niezaplanowane usterki ważona priorytetem (priorytet 1 = waga 3, priorytet 2 = waga 2, priorytet 3 = waga 1).
4. Rozwiązanie solverem CBC z limitem czasu 8 s i limitem liczby usterek 40 (patrz [Porównanie z rozwiązaniem optymalnym](#porównanie-z-rozwiązaniem-optymalnym)).

### 7.3 Symulacja wielodniowa – rolling horizon (`planner/simulate.py`)

Używana w zakładce **Symulacja wielodniowa**:

1. Symulacja przechodzi dzień po dniu (0…liczba dni − 1).
2. Każdego dnia do backlogu dodawane są usterki zgłoszone w tym dniu (`reported_h` w przedziale doby).
3. Backlog jest przeliczany heurystyką zachłanną (7.1) na oknach pogodowych liczonych od bieżącego momentu, z zajętością statków przenoszoną między dniami.
4. Naprawy zaplanowane na dziś są „zatwierdzane" (committed); te zaplanowane na przyszłość wracają do backlogu i mogą zostać przeplanowane innego dnia/statkiem.
5. Po każdym dniu zapisywany jest snapshot: nowe usterki, rozwiązane dziś, backlog po dniu, koszt dnia i skumulowany.

Symulacja wielodniowa celowo używa wyłącznie heurystyki (nigdy solvera MIP) – przeliczanie ILP co dzień symulacji byłoby zbyt wolne dla płynnego demo.

---

## 8. Struktura projektu

```text
OffShore/
├── streamlit_app.py        # Główna aplikacja – punkt wejścia
├── requirements.txt        # Zależności runtime
├── requirements-dev.txt    # Dodatkowe zależności do testów (pytest, hypothesis)
├── INSTRUKCJA.md           # Ten plik
├── README.md               # Skrócona instrukcja startowa
├── launcher.py             # Uruchamiacz dla wersji .exe (PyInstaller)
├── OffShoreMentor.spec     # Konfiguracja PyInstaller
│
├── planner/
│   ├── __init__.py
│   ├── plan.py             # Algorytm planowania (heurystyka) + generatory danych
│   ├── optimizer.py        # Solver optymalny (PuLP/CBC) – porównanie z heurystyką
│   └── simulate.py         # Symulacja wielodniowa (rolling horizon)
│
├── modules/
│   ├── __init__.py
│   └── visual.py           # Silnik animacji statku (pydeck)
│
├── viz/
│   ├── __init__.py
│   └── gantt.py            # Pomocnicze funkcje wykresów Gantta
│
├── tests/
│   ├── test_planner.py     # Testy jednostkowe algorytmu planowania
│   ├── test_simulation.py  # Symulacje Monte Carlo + testy property-based (hypothesis)
│   ├── test_optimizer.py   # Testy solvera optymalnego
│   ├── test_simulate.py    # Testy symulacji wielodniowej
│   ├── test_gantt.py       # Testy wykresu Gantta
│   ├── test_visual.py      # Testy atlasu ikon / mapy
│   ├── test_app_smoke.py   # Smoke test całej aplikacji Streamlit
│   └── _helpers.py         # Wspólne asercje niezmienników harmonogramu
│
├── assets/
│   ├── wind-turbine.png    # Ikona turbiny
│   ├── port.png            # Ikona portu
│   ├── statek.png          # Ikona statku
│   └── icons.png           # Atlas ikon (generowany automatycznie)
│
├── logs/
│   └── animation.log       # Logi aplikacji (rotating, maks. 3 × 2 MB)
│
└── packaging/
    ├── build_exe.bat       # Skrypt budowania .exe (cmd)
    ├── build_exe.ps1       # Skrypt budowania .exe (PowerShell)
    ├── installer.iss       # Konfiguracja instalatora Inno Setup
    └── README_BUILD.md     # Instrukcja budowania .exe i instalatora
```

---

## 9. Testy

Projekt ma zestaw testów `pytest`: testy jednostkowe algorytmu planowania, symulacje Monte Carlo, testy property-based (`hypothesis`), testy solvera optymalnego i symulacji wielodniowej oraz smoke test całej aplikacji Streamlit.

```powershell
pip install -r requirements-dev.txt
python -m pytest -q
```

| Plik | Zakres |
| --- | --- |
| `test_planner.py` | Odległości, tranzyt, progi pogodowe, generatory danych, harmonogramowanie (`planner/plan.py`) |
| `test_simulation.py` | Symulacje Monte Carlo (wiele skal/nasion/progów) + fuzzing `hypothesis` sprawdzający niezmienniki harmonogramu (brak nakładania się rejsów statku, spójność kosztów, zgodność z oknami pogodowymi) |
| `test_optimizer.py` | Solver optymalny (`planner/optimizer.py`): przypadki z policzalnym optimum, brak kandydatów, przewaga nad heurystyką, niezmienniki |
| `test_simulate.py` | Symulacja wielodniowa (`planner/simulate.py`): backlog, koszt skumulowany, brak nakładania się statków w całej symulacji, mała vs. duża flota |
| `test_gantt.py` | Budowa wykresu Gantta (`viz/gantt.py`) |
| `test_visual.py` | Atlas ikon i logika mapowania ikon (`modules/visual.py`) |
| `test_app_smoke.py` | Uruchomienie całej aplikacji (`streamlit.testing.v1.AppTest`) przed i po kliknięciu „Start symulacji" |
| `_helpers.py` | Wspólne asercje niezmienników harmonogramu, reużywane przez powyższe pliki |

---

## 10. Rozwiązywanie problemów

### `ModuleNotFoundError: No module named 'streamlit'`

Nie zainstalowano zależności lub nie aktywowano środowiska wirtualnego.

```powershell
.venv\Scripts\activate
pip install -r requirements.txt
```

### Mapa nie wyświetla się / jest biała

Pydeck wymaga połączenia internetowego do pobrania kafelków tła mapy. Sprawdź połączenie i odśwież stronę (F5).

### Punkty turbiny niewidoczne na mapie

Zdarza się przy pierwszym uruchomieniu gdy atlas ikon jest generowany. Odśwież stronę po zakończeniu symulacji. `Pillow` jest już w `requirements.txt`, więc jeśli problem utrzymuje się, sprawdź czy jest zainstalowany:

```powershell
pip install -r requirements.txt
```

Aplikacja działa też bez Pillow (fallback na prostsze kształty ikon), więc mapa nie powinna być pusta nawet bez tej biblioteki.

### Animacja się nie uruchamia

Kliknij **Start symulacji** i poczekaj aż wyniki się załadują, a dopiero potem kliknij **▶️ Start animacji**.

### Błąd przy uruchomieniu z PyInstaller (wersja .exe)

Upewnij się, że uruchamiasz `OffShoreMentor.exe` z katalogu `dist/OffShoreMentor/` (nie przenosisz samego pliku .exe bez pozostałych plików).

### Wykres Gantta pusty – „Brak zaplanowanych napraw"

Progi pogodowe są za restrykcyjne. Spróbuj:

- Zwiększyć **Próg Hs** (np. do 2,5 m)
- Zwiększyć **Próg wiatru** (np. do 18 m/s)
- Zmniejszyć **Liczbę usterek**

### Przycisk „Porównaj z rozwiązaniem optymalnym” jest nieaktywny

Liczba usterek przekracza limit solvera (40). Zmniejsz **Liczbę usterek** w panelu parametrów, uruchom symulację ponownie i spróbuj jeszcze raz.

### Błąd `ModuleNotFoundError: No module named 'pulp'` lub problem z solverem CBC

Doinstaluj zależności (`pulp` jest już w `requirements.txt`):

```powershell
pip install -r requirements.txt
```

Jeśli solver zwraca status „⏱️ najlepsze znalezione (limit czasu)” zamiast „✅ optimum dowiedzione”, to nie błąd – oznacza, że nie zmieścił się w limicie 8 s i zwrócił najlepsze dotąd znalezione rozwiązanie.

### Logi diagnostyczne

Szczegółowe logi aplikacji zapisywane są w pliku `logs/animation.log`. Przy problemach z mapą lub animacją zajrzyj tam po informacje diagnostyczne.

---

*Projekt zgodny z celami SDG 7 (czysta energia), SDG 9 (innowacje), SDG 13 (działania klimatyczne).*
