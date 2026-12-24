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

- **Losowa (syntetyczna)** – okna pogodowe są generowane. Przy progach domyślnych oknami są okresy spokojne; podniesienie progu Hs lub wiatru dokłada część gorszych godzin.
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
| Godzina zgłoszenia | Od początku horyzontu [h] |
| Czas naprawy | Czas pracy na miejscu: 4, 6, 8, 12 lub 16 h |
| Priorytet | 1 (najpilniejszy) – 3 (najmniej pilny) |
| Moc turbiny | 8, 10, 12 lub 15 MW |
| Położenie | Współrzędne geograficzne turbiny |

### Okno pogodowe (Weather Window)

Przedział czasu, w którym warunki morskie pozwalają pracować.

| Pole | Opis |
| --- | --- |
| Okno pogodowe | Identyfikator okna (np. W001) |
| Początek i koniec | Godziny od początku horyzontu [h] |
| Hs | Wysokość fali znaczącej [m] |
| Wiatr | Prędkość wiatru na 10 m [m/s] |

Okno jest **sprzyjające**, gdy fala nie przekracza progu Hs i wiatr nie przekracza progu wiatru.

### Statek serwisowy (CTV – Crew Transfer Vessel)

| Statek | Prędkość | Zespoły | Stawka dobowa |
| --- | --- | --- | --- |
| Baltic Hawk | 12 kn | 2 | 45 000 PLN |
| North Star | 10 kn | 1 | 32 000 PLN |
| Sea Falcon | 14 kn | 2 | 58 000 PLN |

W symulacji wielodniowej flotę można powiększyć do 6 statków; dodatkowe jednostki (np. „Baltic Hawk II”) mają parametry tych trzech wzorców.

### Limity pracy załóg

| Reguła | Jeden zespół | Dwa zespoły |
| --- | --- | --- |
| Praca w każdych 24 h | najwyżej 12 h | całą dobę |
| Nieprzerwany odpoczynek | co najmniej 11 h | nie jest sprawdzany |
| Praca w tygodniu | najwyżej 48 h | najwyżej 96 h łącznie |
| Wolne bez przerwy w tygodniu | co najmniej 35 h | nie jest sprawdzane |

Tydzień to kolejne 168 h liczone od początku planu.

### Tranzyt i operacja

Tranzyt to odległość port–turbina (wzór haversine) podzielona przez prędkość statku, zaokrąglona w górę do pełnych godzin. Operacja = dojazd + naprawa + powrót i musi się zmieścić w jednym oknie.

### Koszt statków

Jedna stawka dobowa za każdy dzień, w którym statek pracuje, niezależnie od liczby godzin i napraw tego dnia.

### Utracona energia

Prąd, który turbina wyprodukowałaby od zgłoszenia usterki do końca naprawy. Liczony godzina po godzinie: moc turbiny × krzywa mocy przy wietrze w tej godzinie. Turbina rusza przy 3 m/s na piaście, pełną moc daje od 11,5 m/s, a powyżej 25 m/s się wyłącza. Dla usterki niezaplanowanej liczy się do końca horyzontu. **Strata energii [PLN]** to ta energia razy cena z suwaka.

### Wysokość fali znaczącej (Hs)

Średnia z jednej trzeciej najwyższych fal. Domyślny próg dla CTV w programie to 1,5 m.

### Backlog

Usterki jeszcze nienaprawione. W symulacji wielodniowej przechodzą na kolejne dni, więc backlog na koniec pokazuje, czy flota nadąża.

---

## 7. Algorytm planowania

### 7.1 Heurystyka zachłanna (`planner/plan.py`)

1. Usterki są sortowane według priorytetu (1 → 3), a potem godziny zgłoszenia.
2. Dla każdej usterki program przegląda sprzyjające okna od najwcześniejszego.
3. W oknie dla każdego statku szuka pierwszej godziny, od której zmieści się cała operacja, statek jest wolny i załoga nie przekroczy limitów.
4. W pierwszym oknie, w którym któryś statek zdąży, wybiera ten, który skończy najwcześniej.
5. Usterka bez takiego okna zostaje niezaplanowana.

Po ułożeniu planu koszt to suma stawek dobowych za dni pracy statków. Heurystyka jest bardzo szybka, ale nie patrzy na koszt i nie gwarantuje najlepszego wyniku.

### 7.2 Solver optymalny (`planner/optimizer.py`)

1. Tworzy wszystkie wykonalne operacje (usterka, okno, statek, godzina startu co 2 h) i dodaje operacje z planu heurystyki.
2. Każda operacja to zmienna 0/1, a każdy dzień pracy statku to osobna zmienna z jego stawką.
3. Ograniczenia: statek nie robi dwóch rzeczy naraz, załogi mieszczą się w limitach z rozdziału 6, usterka dostaje najwyżej jeden przydział.
4. Cel: najpierw jak najwięcej napraw ważonych pilnością (priorytet 1 = 3, 2 = 2, 3 = 1), dopiero potem jak najmniejsza suma kosztu statków i wartości utraconej energii.
5. Limit to 8 s obliczeń CBC i 40 usterek. Duży model (ponad 4000 operacji) solver poprawia częściami, zaczynając od planu heurystyki. Jeśli nie znajdzie nic lepszego, oddaje plan heurystyki.

### 7.3 Symulacja wielodniowa (`planner/simulate.py`)

1. Program przechodzi dzień po dniu i dodaje do backlogu usterki zgłoszone tego dnia.
2. Planuje backlog heurystyką od bieżącej godziny, z zajętością statków przenoszoną między dniami.
3. Zatwierdza naprawy zaczynające się dziś; późniejsze wracają do backlogu i mogą być przeplanowane.
4. Zapisuje dla dnia: nowe i rozwiązane usterki, backlog, koszt dnia i koszt narastająco.

Solver nie jest tu używany, bo liczenie go każdego dnia trwałoby zbyt długo.

### 7.4 Uproszczenia modelu

- Nie ma nadgodzin, urlopów ani różnicy między dniem a nocą.
- Przy dwóch zespołach pilnowana jest tylko suma 96 h w tygodniu, bez przydziału pracy do zespołów.
- Cena energii jest stała przez cały horyzont.
- Przy pogodzie losowej wiatr poza oknami jest zmyślony (8–22 m/s), więc utracona energia z tych godzin jest umowna.
- Strata dla niezaplanowanych usterek kończy się na końcu horyzontu, więc jest zaniżona.

---

## 8. Struktura projektu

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

Logi trafiają do `logs/`, a atlas ikon mapy do `static/`.

---

## 9. Testy

Na Windows wystarczy `uruchom.bat test` (`ruff` i `pytest`). Ręcznie:

```powershell
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m pytest -q
```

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

## 10. Rozwiązywanie problemów

### Instalator mówi, że na GitHubie nie ma jeszcze wydania

`instaluj.bat` pobiera tylko wydania o numerze `vX.Y.Z`. Poproś autora o opublikowanie wydania.

### Instalacja Pythona lub pakietów się nie udaje

Sprawdź internet. Potrzebny jest 64-bitowy Python 3.11–3.14 (zalecany 3.12); nowsze i 32-bitowe nie mają gotowych pakietów.

### `ModuleNotFoundError: No module named …`

Uruchom program przez `uruchom.bat`, który doinstaluje braki. Ręcznie:

```powershell
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

### Przeglądarka pokazuje inną aplikację

Port 8501 może zajmować inny program. `uruchom.bat` wybiera wtedy następny wolny port i wypisuje adres w oknie konsoli.

### Mapa ma szare lub białe tło

Tło mapy wymaga internetu. Sprawdź połączenie i odśwież stronę (F5).

### Ikony na mapie są niewidoczne

Przy pierwszym uruchomieniu atlas ikon dopiero powstaje. Odśwież stronę po zakończeniu symulacji.

### Wykres Gantta jest pusty

Progi są za ostre dla wybranej pogody. Zwiększ je, wybierz inny miesiąc albo zmniejsz liczbę usterek.

### Przycisk porównania z solverem jest nieaktywny

Zmniejsz **Liczbę usterek** do 40 lub mniej i kliknij **Start symulacji**.

### Porównanie trwa długo albo kończy się statusem „limit czasu”

To nie błąd. Na słabszym komputerze budowa modelu i obliczenia mogą potrwać kilkanaście sekund lub dłużej, a wynik to wtedy najlepszy znaleziony plan.

### Mentor AI jest niedostępny

Uruchom `uruchom.bat ai`. Potrzeba co najmniej 8 GB RAM i kilku GB wolnego miejsca.

### Wersja `.exe` się nie uruchamia

Uruchamiaj `OffShoreMentor.exe` z katalogu `dist/OffShoreMentor/`, razem z pozostałymi plikami.

### Logi diagnostyczne

Aplikacja zapisuje logi w `logs/animation.log`, a wersja `.exe` także w `logs/launcher.log`. Gdy obok programu nie wolno pisać (np. w `Program Files`), logi są w `%LOCALAPPDATA%\OffShoreMentor\logs`.

---

*Projekt zgodny z celami SDG 7 (czysta energia), SDG 9 (innowacje), SDG 13 (działania klimatyczne).*
