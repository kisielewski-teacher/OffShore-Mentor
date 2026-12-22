# TODO – przygotowanie Offshore Mentor do sprzedaży

Ten plik śledzi zadania związane z czyszczeniem projektu, weryfikacją licencji
i przygotowaniem programu do sprzedaży. Ukończone punkty są usuwane z listy;
nowe wynikłe potrzeby są dopisywane.

Ostatnia aktualizacja: 2026-09-27 (wersja release bez okna konsoli + logowanie/dialog błędów)

## Do zrobienia — konkurs HH (zakres prac i podział: Wodziński = interfejs i wdrożenie, Duras = logika i dane, Piekarski = edukacja i opis)

- [ ] Wskaźnik MWh (zrobiony w `planner/plan.py` i KPI): ulepszyć model — losować moc turbin (dziś stałe 12 MW), uzależnić produkcję od prędkości wiatru zamiast stałego współczynnika 0,45 (po dodaniu realnych danych pogodowych), dodać cenę energii i stratę w PLN, uwzględnić MWh w solverze optymalnym i w porównaniu z heurystyką.
- [ ] Tryb „Mentor” (zrobiony: zakładka „Mentor”, `planner/mentor.py`): diagnoza niezaplanowanych napraw, eksperymenty „zgadnij i sprawdź”, słowniczek. Do dopracowania (Piekarski): przejrzeć teksty z nauczycielem, dodać zadania z celem (np. „zaplanuj ≥ 80% napraw taniej niż X PLN”) z oceną wyniku, pytania o solver MIP i heurystykę, wersję przetestować z uczniami, sprawdzić czytelność na telefonie i dostępność (kontrast, czytnik ekranu).
- [ ] Realne dane pogodowe (zrobione: `planner/weather.py`, `data/pogoda_baltyk_2024.csv`, wybór miesiąca w interfejsie). Do dopracowania: (1) **licencja przed sprzedażą** — darmowe API Open-Meteo jest niekomercyjne, więc przy sprzedaży pobrać dane z ERA5 (Copernicus, wymaga konta) lub wykupić plan komercyjny i wpisać atrybucję w aplikacji (dziś tylko w `THIRD_PARTY_LICENSES.md` i opisie pola „Pogoda”); (2) więcej lat (`python tools/pobierz_pogode.py ROK`) i wybór roku; (3) wiatr na wysokości piasty (100 m) do produkcji energii, a próg bezpieczeństwa dla wiatru 10 m; (4) Hs z modelu to wartość w siatce ok. 5 km, nie boja — zaznaczyć to uczniom; (5) wykres pogody z oznaczonymi oknami w interfejsie, żeby uczeń widział, skąd biorą się okna.
- [ ] Moduł AI (zrobiony: `planner/ai_mentor.py`, sekcja 3 w zakładce „Mentor”, `requirements-ai.txt`; opcjonalny, model `claude-opus-5-5`, klucz tylko z `ANTHROPIC_API_KEY`). **Niesprawdzony na żywo** — testy używają atrapy klienta i zamockowanego transportu, bo na tym komputerze nie było klucza. Do zrobienia: (1) jedno prawdziwe wywołanie z kluczem i ocena jakości odpowiedzi (czy naprawdę zadaje pytania naprowadzające); (2) ustalić, kto płaci za API w szkole (klucz szkoły, limit wydatków w konsoli Anthropic, ewentualnie tańszy model `claude-haiku-5-5` — decyzja kosztowa do podjęcia z nauczycielem); (3) dopisać `anthropic` do `hiddenimports` w `OffShoreMentor.spec`, jeśli AI ma działać w `.exe`; (4) sprawdzić licencje zależności SDK; (5) regulamin/RODO: pytania ucznia trafiają do zewnętrznego API — opisać to w polityce prywatności i zadecydować, czy uczniowie niepełnoletni mogą z tego korzystać; (6) test klucza ograniczonego do jednego modelu.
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
