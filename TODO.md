# TODO – przygotowanie Offshore Mentor do sprzedaży

Ten plik śledzi zadania związane z czyszczeniem projektu, weryfikacją licencji
i przygotowaniem programu do sprzedaży. Ukończone punkty są usuwane z listy;
nowe wynikłe potrzeby są dopisywane.

Ostatnia aktualizacja: 2026-12-22 (model utraconej energii: moc turbin, wiatr, cena, solver)

## Do zrobienia — konkurs HH (zakres prac i podział: Wodziński = interfejs i wdrożenie, Duras = logika i dane, Piekarski = edukacja i opis)

- [ ] Tryb „Mentor” (zrobiony: zakładka „Mentor”, `planner/mentor.py`): diagnoza niezaplanowanych napraw, eksperymenty „zgadnij i sprawdź”, słowniczek. Są też zadania z celem i quiz; układ na telefonie, kontrast i język strony sprawdza `testy/dostepnosc.js`. Do zrobienia (Piekarski): przejrzeć teksty z nauczycielem, przetestować z uczniami, odsłuchać czytnikiem ekranu (NVDA lub Narrator) i sprawdzić na prawdziwym telefonie.
- [ ] Liczby poza zakładką „Mentor” mają zapis angielski (`1,318,000`, `1.5 m`), więc czytnik ekranu i uczeń mogą wziąć przecinek za ułamek. Ujednolicić na zapis polski w całym `streamlit_app.py` (w „Mentorze” robi to funkcja `spaced`).
- [ ] Realne dane pogodowe (zrobione: `planner/weather.py`, `data/pogoda_baltyk_2024.csv`, wybór miesiąca w interfejsie). Do dopracowania: (1) **licencja przed sprzedażą** — darmowe API Open-Meteo jest niekomercyjne, więc przy sprzedaży pobrać dane z ERA5 (Copernicus, wymaga konta) lub wykupić plan komercyjny i wpisać atrybucję w aplikacji (dziś tylko w `THIRD_PARTY_LICENSES.md` i opisie pola „Pogoda”); (2) więcej lat (`python tools/pobierz_pogode.py ROK`) i wybór roku; (3) wiatr na wysokości piasty (100 m) do produkcji energii, a próg bezpieczeństwa dla wiatru 10 m; (4) Hs z modelu to wartość w siatce ok. 5 km, nie boja — zaznaczyć to uczniom; (5) wykres pogody z oznaczonymi oknami w interfejsie, żeby uczeń widział, skąd biorą się okna.
- [ ] Moduł AI (zrobiony: `planner/ai_mentor.py`, sekcja 3 w zakładce „Mentor”; instalacja u uczniów: `przygotuj_ai.ps1` wywoływany z `uruchom.bat`). Trzech dostawców wybieranych automatycznie: **Ollama lokalnie** (darmowy, dane zostają na komputerze; **Bielik-11B `Q4_K_M` przy RAM ≥ 15 GB** (komputer „16 GB” zgłasza 15,x), Bielik-4.5B `Q8_0` przy 12–15 GB, `llama3.2:3b` przy 8–12 GB; na procesorze Ryzen 5 7533HS Bielik 11B odpowiada średnio 62 s, 4.5B ok. 24 s), **Hugging Face** (`HF_TOKEN`; konto bez karty dostaje 402), płatny **Claude** (`requirements-ai.txt`). Do zrobienia: (1) **przetestować instalację na czystym komputerze** (bez Ollamy i modelu): cichy instalator Ollama (`/SILENT /NORESTART`) i pobranie ok. 8,2 GB (Bielik 11B + Ollama) nie były sprawdzone na żywo — tylko logika decyzji (testy z symulowanym sprzętem), polecenia `ollama pull` i adres instalatora; (2) 30-sekundowy domyślny „tak” przy pobieraniu kilku GB może być uciążliwy na łączach limitowanych w szkole — rozważyć domyślne „nie” albo wcześniejsze pobranie modelu na pendrive/serwer szkolny (`OLLAMA_MODELS`); (3) jakość: na 8 próbach Bielik 11B nie pomylił się merytorycznie ani razu (4.5B: błędy typu „17 statków było zajętych”, Qwen 2.5 7B: zmyślenia i łamana polszczyzna), ale 11B jest ok. 2,5 razy wolniejszy — sprawdzić czas na słabszych komputerach szkolnych (8–16 GB RAM, bez GPU) i rozważyć domyślnie 4.5B przy 15–16 GB; uczniowie, którzy już mają model z wcześniejszej instalacji, nie dostaną 11B automatycznie (skrypt uznaje każdy model czatu za gotowy) — dopisać opcję aktualizacji; zapisać skrypt porównania modeli (te same scenariusze, N powtórzeń, kontrola liczb) w `testy/` albo `tools/` i dodać walidację liczb w odpowiedzi; (3a) Bielik 11B potrafi przypisać całą utraconą energię tylko niezaplanowanym naprawom (widać na zrzucie 10) — opisać liczby w poleceniu dokładniej; (4) Hugging Face: token wklejony wcześniej do czatu unieważnić (Revoke), usunąć zmienną użytkownika `HF_TOKEN` na komputerze autora; (5) licencja modelu Bielik (Apache-2.0 wg karty modelu — potwierdzić) i atrybucja SpeakLeash/ACK Cyfronet w aplikacji i podręczniku; (6) `anthropic` do `hiddenimports` w `OffShoreMentor.spec`, jeśli płatny dostawca ma działać w `.exe`; wersja `.exe` nie uruchamia dziś `przygotuj_ai.ps1` — zdecydować, czy instalator Inno ma to robić; (7) regulamin/RODO: przy Hugging Face i Claude pytania uczniów trafiają do zewnętrznego API (Ollama nie) — opisać w polityce prywatności.
- [ ] Interfejs i wdrożenie (Wodziński): pokazać nowe wskaźniki i tryb „Mentor” w `streamlit_app.py` (772 linie, rozważyć podział na moduły) oraz wdrożyć wersję online na potrzeby konkursu.
- [ ] Opis projektu na konkurs (Piekarski): osobny od dokumentacji sprzedażowej. README i podręcznik ucznia opisują dziś instalację i obsługę, a nie założenia edukacyjne.
- [ ] Zdecydować, co z kierunkiem sprzedażowym: obecne zadania dotyczą licencji i `.exe`. Po konkursie wrócić do nich albo je odłożyć.

## Pomysły

- [ ] Aplikacja na telefon — **do zrobienia, gdy będzie czas; nie na konkurs, ewentualnie na sprzedaż** (decyzja z 2026-12-22). Droga, od której zacząć: na razie nie robić osobnej apki, tylko wdrożyć wersję WWW (punkt „Interfejs i wdrożenie”), sprawdzić ją na prawdziwych telefonach i dać uczniom link oraz „dodaj do ekranu głównego”. Wrócić do tematu, gdy będą użytkownicy lub klienci, którzy potrzebują sklepu: wtedy nakładka (TWA/WebView) na wersję WWW do Google Play. Nie przepisywać na aplikację działającą offline bez wyraźnej potrzeby: aplikacja to Python i Streamlit z solverem CBC, więc oznaczałoby to drugą bazę kodu. Do uwzględnienia: hosting i obciążenie serwera solverem przy całej klasie, mentor AI (lokalna Ollama nie zadziała na telefonie), licencja danych pogodowych przy sprzedaży, polityka prywatności, aktualne wymagania konta Google Play.

## Do zrobienia — prawne / licencyjne

- [ ] `LICENSE.txt` to szablon — przed faktyczną sprzedażą uzupełnić dane autora/firmy, jurysdykcję, warunki wsparcia/zwrotów i **skonsultować z prawnikiem**.
- [ ] Przy każdej aktualizacji `requirements.txt` ponownie zweryfikować licencje nowych/zmienionych zależności (`pip show <pakiet>` lub `pip-licenses`).
- [ ] Zdecydować i spisać model sprzedaży (jednorazowa licencja / subskrypcja / liczba stanowisk) i odzwierciedlić to w `LICENSE.txt` oraz w materiałach sprzedażowych.

## Do zrobienia — pakowanie / dystrybucja (.exe, instalator)

- [ ] **Wymaga zakupu przez Ciebie:** certyfikat code-signing (OV/EV) od CA (np. DigiCert, Sectigo, SSL.com) — to jedyny krok, którego nie da się zautomatyzować (wymaga weryfikacji tożsamości firmy/autora przez CA i płatności). Skrypty budowania (`packaging/build_exe.ps1` — parametry `-CertPath`/`-CertPassword`, oraz `packaging/installer.iss` — sekcja `SignTool`) są już przygotowane do podpisywania .exe/instalatora, wystarczy podać certyfikat (instrukcja: `packaging/README_BUILD.md`, sekcja "Code signing"). Bez tego Windows SmartScreen będzie ostrzegał kupujących przy pierwszym uruchomieniu.
- [ ] `packaging/version_info.txt` (metadane wersji .exe) ma placeholder `CompanyName`/`LegalCopyright` = "Offshore Mentor" — uzupełnić realną nazwą firmy/autora (spójnie z `LICENSE.txt`) i synchronizować numer wersji przy każdym wydaniu z `AppVersion` w `installer.iss`.

## Do zrobienia — jakość / utrzymanie

- [ ] Ostrzeżenia w testach: `Image.getdata` jest przestarzałe w Pillow 14 (użyć `get_flattened_data` w `tests/test_visual.py`) i ostrzeżenie o palecie z przezroczystością przy wczytywaniu `assets/statek.png` — przekonwertować źródła ikon do prawdziwego RGBA.
- [ ] Brak CI (np. GitHub Actions) uruchamiającego `pytest` + `ruff` automatycznie przy każdym push/PR — zalecane przed sprzedażą, aby wyłapywać regresje.

## Do zrobienia — materiały sprzedażowe

- [ ] Przygotować krótki opis produktu / landing page / cennik (obecny `README.md` i `INSTRUKCJA.md` są dokumentacją techniczną, nie materiałem marketingowym).
- [ ] Materiały wizualne: zrzuty są w `zrzuty/` (odtwarza je `testy/zrzuty.js`). Do zrobienia: demo wideo. W tle mapy jest szara powierzchnia bez kafelków (w trybie headless kafelki CARTO się nie wczytują) — sprawdzić mapę w zwykłej przeglądarce. Ikony turbin są cienkie i małe na mapie — rozważyć większy rozmiar (`getIconSize`) albo pogrubienie.

## Do zrobienia — instalator / dystrybucja

- [ ] Repozytorium `kisielewski-teacher/OffShore-Mentor` jest **publiczne** (sprawdzone 2026-12-22), więc link z `instaluj.bat` działa. Sprawdzić, czy w historii nie ma danych poufnych, bo jest już widoczna dla wszystkich.
- [ ] `instaluj.bat` pobiera gałąź `master`; po ustabilizowaniu przejść na tagowane wydania (GitHub Releases), żeby odbiorcy nie dostawali niedokończonych zmian.
- [ ] Przetestować `uruchom.bat` na komputerach uczniów z różnymi wersjami Pythona (3.10–3.14, 32-bit, Microsoft Store); gdy `requirements.txt` zostanie zaktualizowany, sprawdzić, czy nowe wersje mają gotowe pakiety (wheels) dla wszystkich obsługiwanych wersji Pythona.
- [ ] Zaktualizować `INSTRUKCJA.md` (rozdz. 3–5) i `README.md`: instalacja przez `instaluj.bat`, mentor AI (`przygotuj_ai.ps1`, `uruchom.bat bezai` i `uruchom.bat ai`), zakładka „Mentor”, pogoda rzeczywista, cena energii, 6 wskaźników KPI, porównanie z solverem. Treść można przenieść z `tools/podrecznik.py`.
- [ ] Podręcznik ucznia (`tools/podrecznik.py` buduje `PODRECZNIK_UCZNIA.pdf`): rozesłać uczniom nowe wydanie i dać do przeczytania nauczycielowi; rysunki 1, 2, 3 i 5 oraz mapa na okładce (`docs/podrecznik/`) to obrazki bez źródeł — przy zmianie programu trzeba je narysować w generatorze. Po zmianie interfejsu przebudować PDF (nic tego dziś nie pilnuje).
- [ ] Pogoda losowa ma wszystkie okna z Hs ≤ 1,4 m i wiatrem ≤ 14 m/s, więc eksperymenty Mentora z wyższymi progami nic przy niej nie zmieniają i uczeń może uznać progi za bez znaczenia. Rozszerzyć zakres w `gen_windows` (okna odrzucane przez próg) albo pokazać w Mentorze wyjaśnienie.
