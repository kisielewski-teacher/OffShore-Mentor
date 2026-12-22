# TODO – przygotowanie Offshore Mentor do sprzedaży

Ten plik śledzi zadania związane z czyszczeniem projektu, weryfikacją licencji
i przygotowaniem programu do sprzedaży. Ukończone punkty są usuwane z listy;
nowe wynikłe potrzeby są dopisywane.

Ostatnia aktualizacja: 2026-09-27 (wersja release bez okna konsoli + logowanie/dialog błędów)

## Do zrobienia — konkurs HH (zakres prac i podział: Wodziński = interfejs i wdrożenie, Duras = logika i dane, Piekarski = edukacja i opis)

- [ ] Wskaźnik MWh (zrobiony w `planner/plan.py` i KPI): ulepszyć model — losować moc turbin (dziś stałe 12 MW), uzależnić produkcję od prędkości wiatru zamiast stałego współczynnika 0,45 (po dodaniu realnych danych pogodowych), dodać cenę energii i stratę w PLN, uwzględnić MWh w solverze optymalnym i w porównaniu z heurystyką.
- [ ] Tryb nauki „Mentor” (Piekarski): w kodzie jest tylko nazwa w tytule. Dodać tryb edukacyjny: wskazówki, zadania dla ucznia, pytania kontrolne z wyjaśnieniem wyniku (np. dlaczego heurystyka traci względem optimum).
- [ ] Scenariusz na realnych danych pogodowych (Duras): `gen_windows` w `planner/plan.py` losuje Hs (0,3–1,4 m) i wiatr (3–14 m/s). Dodać wczytanie danych historycznych (np. ERA5 lub Open-Meteo dla Bałtyku) do listy `Window` i wybór scenariusza w interfejsie. Zapisać w repozytorium plik z danymi, żeby aplikacja działała offline. Sprawdzić licencję źródła danych.
- [ ] Opcjonalny moduł AI (bonus 0–2 pkt): zdecydować, czy się opłaca. Pomysł: komentarz „mentora” do wyniku symulacji. Wymaga klucza API przez zmienną środowiskową i obsługi braku sieci. Aplikacja ma działać także bez modułu.
- [ ] Interfejs i wdrożenie (Wodziński): pokazać nowe wskaźniki i tryb „Mentor” w `streamlit_app.py` (772 linie, rozważyć podział na moduły) oraz wdrożyć wersję online na potrzeby konkursu.
- [ ] Opis projektu na konkurs (Piekarski): osobny od dokumentacji sprzedażowej. README i podręcznik ucznia opisują dziś instalację i obsługę, a nie założenia edukacyjne.
- [ ] Zdecydować, co z kierunkiem sprzedażowym: obecne zadania dotyczą licencji i `.exe`. Po konkursie wrócić do nich albo je odłożyć.

## Do zrobienia — prawne / licencyjne

- [ ] `LICENSE.txt` to szablon — przed faktyczną sprzedażą uzupełnić dane autora/firmy, jurysdykcję, warunki wsparcia/zwrotów i **skonsultować z prawnikiem**.
- [ ] Przy każdej aktualizacji `requirements.txt` ponownie zweryfikować licencje nowych/zmienionych zależności (`pip show <pakiet>` lub `pip-licenses`).
- [ ] Zdecydować i spisać model sprzedaży (jednorazowa licencja / subskrypcja / liczba stanowisk) i odzwierciedlić to w `LICENSE.txt` oraz w materiałach sprzedażowych.

## Do zrobienia — pakowanie / dystrybucja (.exe, instalator)

- [ ] **Wymaga zakupu przez Ciebie:** certyfikat code-signing (OV/EV) od CA (np. DigiCert, Sectigo, SSL.com) — to jedyny krok, którego nie da się zautomatyzować (wymaga weryfikacji tożsamości firmy/autora przez CA i płatności). Skrypty budowania (`packaging/build_exe.ps1` — parametry `-CertPath`/`-CertPassword`, oraz `packaging/installer.iss` — sekcja `SignTool`) są już przygotowane do podpisywania .exe/instalatora, wystarczy podać certyfikat (instrukcja: `packaging/README_BUILD.md`, sekcja "Code signing"). Bez tego Windows SmartScreen będzie ostrzegał kupujących przy pierwszym uruchomieniu.
- [ ] `packaging/version_info.txt` (metadane wersji .exe) ma placeholder `CompanyName`/`LegalCopyright` = "Offshore Mentor" — uzupełnić realną nazwą firmy/autora (spójnie z `LICENSE.txt`) i synchronizować numer wersji przy każdym wydaniu z `AppVersion` w `installer.iss`.

## Do zrobienia — jakość / utrzymanie

- [ ] Brak CI (np. GitHub Actions) uruchamiającego `pytest` + `ruff` automatycznie przy każdym push/PR — zalecane przed sprzedażą, aby wyłapywać regresje.

## Do zrobienia — materiały sprzedażowe

- [ ] Przygotować krótki opis produktu / landing page / cennik (obecny `README.md` i `INSTRUKCJA.md` są dokumentacją techniczną, nie materiałem marketingowym).
- [ ] Przygotować zrzuty ekranu / demo wideo aplikacji do materiałów sprzedażowych.

## Do zrobienia — instalator / dystrybucja

- [ ] Repozytorium `kisielewski-teacher/OffShore-Mentor` jest **publiczne** (sprawdzone 2026-12-22), więc link z `instaluj.bat` działa. Sprawdzić, czy w historii nie ma danych poufnych, bo jest już widoczna dla wszystkich.
- [ ] `instaluj.bat` pobiera gałąź `master`; po ustabilizowaniu przejść na tagowane wydania (GitHub Releases), żeby odbiorcy nie dostawali niedokończonych zmian.
- [ ] Przetestować `uruchom.bat` na komputerach uczniów z różnymi wersjami Pythona (3.10–3.14, 32-bit, Microsoft Store); gdy `requirements.txt` zostanie zaktualizowany, sprawdzić, czy nowe wersje mają gotowe pakiety (wheels) dla wszystkich obsługiwanych wersji Pythona.
- [ ] Zaktualizować dokumentację (`PODRECZNIK_UCZNIA.pdf` rozdz. 10–11, `INSTRUKCJA.md` rozdz. 3–4, `README.md`): instalacja przez `instaluj.bat` (link do wydania), skrót "OffShore Mentor" na pulpicie, automatyczna instalacja Pythona 3.12 i wymóg 64-bitowego Pythona 3.10–3.14. Po aktualizacji wysłać uczniom nową wersję podręcznika.
