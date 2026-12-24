# TODO – przygotowanie Offshore Mentor do sprzedaży

Ten plik śledzi zadania związane z czyszczeniem projektu, weryfikacją licencji
i przygotowaniem programu do sprzedaży. Ukończone punkty są usuwane z listy;
nowe wynikłe potrzeby są dopisywane.

Ostatnia aktualizacja: 2026-12-22 (model utraconej energii: moc turbin, wiatr, cena, solver)

## Do zrobienia — konkurs HH (zakres prac i podział: Wodziński = interfejs i wdrożenie, Duras = logika i dane, Piekarski = edukacja i opis)

- [ ] Realne dane pogodowe (zrobione: lata 2023–2025, wiatr 100 m do produkcji, wykres okien, źródło w aplikacji): na konkurs zostaje darmowe API (decyzja z 2026-12-23); **licencja przed sprzedażą** — darmowe API Open-Meteo jest niekomercyjne, więc przy sprzedaży pobrać dane z ERA5 (Copernicus, wymaga konta) albo wykupić plan komercyjny.
- [ ] **Wdrożenie online — potrzebne do zgłoszenia** (termin 31.01.2027): regulamin (pkt 19) chce strony pod publicznym adresem albo kodu, który da się uruchomić bez dodatkowej konfiguracji (instalacja do 10 minut razem z pobieraniem): na `share.streamlit.io` zalogować się kontem GitHub z dostępem do repozytorium, wybrać `kisielewski-teacher/OffShore-Mentor`, gałąź `master`, plik `streamlit_app.py`, a w ustawieniach zaawansowanych Python 3.12. Po wdrożeniu przejść wszystkie zakładki (solver na słabym serwerze może dać gorszy wynik) i otworzyć stronę przed samym pokazem, bo uśpiona budzi się z opóźnieniem. Pakiety dla Linuksa sprawdzone (2026-12-23), samej aplikacji na Linuksie nie uruchamiano. Mentor AI online nie działa (brak Ollamy).
- [ ] **Zgłoszenie do Hack Heroes** (`https://hackheroes.pl/index.php/regulamin/`): zespół zgłoszony; (1) do 31.01.2027, godz. 23:59, wysłać link do repozytorium, opis i działającą aplikację; (2) porównać `OPIS_PROJEKTU.docx` z polami formularza opisu i dopisać imiona zespołu; (3) jeśli ktoś odda instalację zamiast strony: domyślne pobieranie modelu AI (kilka GB) nie mieści się w 10 minutach, więc w instrukcji dla komisji podać `uruchom.bat bezai`.
- [ ] Zdecydować, co z kierunkiem sprzedażowym: obecne zadania dotyczą licencji i `.exe`. Po konkursie wrócić do nich albo je odłożyć.

## Do zrobienia — prawne / licencyjne

- [ ] `LICENSE.txt` to szablon — przed faktyczną sprzedażą uzupełnić dane autora/firmy, jurysdykcję, warunki wsparcia/zwrotów i **skonsultować z prawnikiem**.
- [ ] Przy każdej aktualizacji `requirements.txt` ponownie zweryfikować licencje nowych/zmienionych zależności (`pip show <pakiet>` lub `pip-licenses`).
- [ ] Zdecydować i spisać model sprzedaży (jednorazowa licencja / subskrypcja / liczba stanowisk) i odzwierciedlić to w `LICENSE.txt` oraz w materiałach sprzedażowych.

## Do zrobienia — pakowanie / dystrybucja (.exe, instalator)

- [ ] **Wymaga zakupu przez Ciebie:** certyfikat code-signing (OV/EV) od CA (np. DigiCert, Sectigo, SSL.com) — to jedyny krok, którego nie da się zautomatyzować (wymaga weryfikacji tożsamości firmy/autora przez CA i płatności). Skrypty budowania (`packaging/build_exe.ps1` — parametry `-CertPath`/`-CertPassword`, oraz `packaging/installer.iss` — sekcja `SignTool`) są już przygotowane do podpisywania .exe/instalatora, wystarczy podać certyfikat (instrukcja: `packaging/README_BUILD.md`, sekcja "Code signing"). Bez tego Windows SmartScreen będzie ostrzegał kupujących przy pierwszym uruchomieniu.
- [ ] Przed sprzedażą: w `packaging/version_info.txt` zastąpić `CompanyName`/`LegalCopyright` = "Offshore Mentor" nazwą firmy lub autora (spójnie z `LICENSE.txt`). Zgodność numeru wersji pilnuje `tests/test_version.py`.

## Do zrobienia — jakość / utrzymanie

- [ ] `PuLP 4` psuje solver (brak `PULP_CBC_CMD`, aplikacja po cichu oddaje plan heurystyki): zostać przy 3.3.2, dopóki `planner/optimizer.py` nie zostanie przerobiony. Nowy `ruff 0.17` zgłasza też 280 uwag, więc aktualizować go osobno.
- [ ] Ostrzeżenie w testach na czystej instalacji (numpy 2.5, `tests/test_weather.py:120`, jednostka „generic” w timedelta): `requirements.txt` nie przypina numpy, więc nowa wersja może to kiedyś zamienić w błąd; przypiąć numpy albo poprawić po aktualizacji pandas.

## Do zrobienia — materiały sprzedażowe

- [ ] Przygotować krótki opis produktu / landing page / cennik (obecny `README.md` i `INSTRUKCJA.md` są dokumentacją techniczną, nie materiałem marketingowym).

## Do zrobienia — instalator / dystrybucja

- [ ] Publiczne repozytorium, gałąź `main` (stara, z lutego 2026): leży w niej `OffShore.7z` (6 części, 135 MB) z kopią całego katalogu, w tym `.venv`, logami i ścieżkami z nazwą konta Windows. Skan historii (2026-12-23) nie znalazł tokenów, haseł ani kluczy. Usunąć gałąź po decyzji; domyślna jest `master`, więc nic z niej nie korzysta.
- [ ] Wydanie `v1.1.0` z nowym `instaluj.bat` jest opublikowane (2026-12-24). Uczniom ze starą kopią instalatora (pobiera `master`) rozesłać nową i sprawdzić instalację od zera na czystym komputerze.
- [ ] Przetestować `uruchom.bat` na komputerach uczniów z różnymi wersjami Pythona (3.11–3.14, 32-bit, Microsoft Store); gdy `requirements.txt` zostanie zaktualizowany, sprawdzić, czy nowe wersje mają gotowe pakiety (wheels) dla wszystkich obsługiwanych wersji Pythona.
- [ ] `.exe` po instalacji w `Program Files` (`packaging/installer.iss`, `DefaultDirName={pf}`) prawdopodobnie nie wystartuje: aplikacja zapisuje `logs/` i `static/` obok swoich plików, a tam zwykły użytkownik nie może pisać. Instalować do `{localappdata}` albo przenieść zapis; potem zbudować instalator i sprawdzić na koncie bez praw administratora.
- [ ] `.exe` działa bez okna, więc po zamknięciu przeglądarki zostaje w tle i da się go zamknąć tylko w Menedżerze zadań. Dodać ikonę w zasobniku, przycisk „Zakończ” albo zostawić konsolę.
- [ ] `OffShoreMentor.spec` w repozytorium jest nieaktualny, a `packaging/build_exe.ps1` go nadpisuje przy każdym budowaniu (opcja `--name`). Usunąć plik z repozytorium i z opisów albo budować z niego.
- [ ] Sprawdzić `.exe` na czystym komputerze bez Pythona (dotąd zbudowany i przeklikany tylko na komputerze autora, 2026-12-24); w wydaniu dla klientów wyłączyć też dymek Streamlit „Help agents write better apps”, jeśli się tam pojawia.
- [ ] Podręcznik ucznia (`tools/podrecznik.py` buduje `PODRECZNIK_UCZNIA.pdf`): rozesłać uczniom nowe wydanie i dać do przeczytania nauczycielowi; rysunki 1, 2, 3 i 5 oraz mapa na okładce (`docs/podrecznik/`) to obrazki bez źródeł — przy zmianie programu trzeba je narysować w generatorze. Po zmianie interfejsu przebudować PDF (nic tego dziś nie pilnuje).
- [ ] Pogoda losowa ma wszystkie okna z Hs ≤ 1,4 m i wiatrem ≤ 14 m/s, więc eksperymenty Mentora z wyższymi progami nic przy niej nie zmieniają i uczeń może uznać progi za bez znaczenia. Rozszerzyć zakres w `gen_windows` (okna odrzucane przez próg) albo pokazać w Mentorze wyjaśnienie.

## Pomysły

- [ ] Aplikacja na telefon — **do zrobienia, gdy będzie czas; nie na konkurs, ewentualnie na sprzedaż** (decyzja z 2026-12-22). Droga, od której zacząć: na razie nie robić osobnej apki, tylko wdrożyć wersję WWW (punkt „Interfejs i wdrożenie”), sprawdzić ją na prawdziwych telefonach i dać uczniom link oraz „dodaj do ekranu głównego”. Wrócić do tematu, gdy będą użytkownicy lub klienci, którzy potrzebują sklepu: wtedy nakładka (TWA/WebView) na wersję WWW do Google Play. Nie przepisywać na aplikację działającą offline bez wyraźnej potrzeby: aplikacja to Python i Streamlit z solverem CBC, więc oznaczałoby to drugą bazę kodu. Do uwzględnienia: hosting i obciążenie serwera solverem przy całej klasie, mentor AI (lokalna Ollama nie zadziała na telefonie), licencja danych pogodowych przy sprzedaży, polityka prywatności, aktualne wymagania konta Google Play.
- [ ] Dodatkowa mała aplikacja na telefon obok głównej (pomysł z 2026-12-23, po konkursie): sam tryb „Mentor” (quiz i zadania z wyborem floty), bez solvera i mentora AI, działający bez internetu. Zadania liczy tylko heurystyka, więc nie potrzeba serwera; do sprawdzenia, czy przepisać reguły `planner/plan.py` na JavaScript (PWA), czy uruchomić Pythona w przeglądarce. Przy przepisaniu pilnować testami, że obie wersje dają te same wyniki.
