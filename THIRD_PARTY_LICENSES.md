# Licencje bibliotek zewnętrznych (Third-Party Licenses)

Offshore Mentor jest oprogramowaniem własnościowym (zob. [LICENSE.txt](LICENSE.txt)),
ale korzysta z poniższych bibliotek open-source. Wszystkie wymienione licencje
są permisywne lub słabo copyleftowe (plikowo) i **pozwalają na dystrybucję
w produkcie zamkniętoźródłowym (closed-source)**, pod warunkiem zachowania
wymaganych informacji o prawach autorskich/licencji (co niniejszy plik
realizuje).

## Zależności uruchomieniowe (dystrybuowane razem z aplikacją / .exe)

| Biblioteka | Wersja (sprawdzona) | Licencja | Uwagi dot. komercyjnego użycia |
| --- | --- | --- | --- |
| [Streamlit](https://streamlit.io) | 1.69.0 | Apache-2.0 | Permisywna, wymaga zachowania noty copyright; brak wymogu ujawnienia kodu własnego |
| [pandas](https://pandas.pydata.org) | 2.3.3 | BSD-3-Clause | Permisywna |
| [NumPy](https://numpy.org) | 2.4.2 | BSD-3-Clause (oraz 0BSD, MIT, Zlib, CC0-1.0 dla dołączonych części) | Permisywna |
| [Vega-Altair](https://altair-viz.github.io) | 6.4.0 | BSD-3-Clause | Permisywna |
| [pydeck](https://github.com/visgl/deck.gl) | 0.9.4 | Apache-2.0 | Permisywna |
| [Pillow](https://python-pillow.github.io) | 13.0.0 | MIT-CMU (HPND-style) | Permisywna, wywodzi się z libImaging/PIL |
| [PuLP](https://github.com/coin-or/pulp) | 3.3.2 | MIT | Permisywna |
| CBC (Coin-OR Branch and Cut) — solver MIP dołączany przez PuLP jako binarka | wg dystrybucji PuLP | EPL-2.0 (Eclipse Public License 2.0) | Słaby copyleft **plikowy** — dotyczy tylko plików źródłowych CBC. Aplikacja wywołuje CBC jako osobny proces (subprocess), nie linkuje ani nie modyfikuje jego kodu, więc dystrybucja niezmodyfikowanej binarki w produkcie closed-source jest dozwolona. Kod źródłowy CBC pozostaje publicznie dostępny na https://github.com/coin-or/Cbc |

## Zależności deweloperskie (NIE są dystrybuowane w produkcie/.exe)

| Biblioteka | Wersja | Licencja | Uwagi |
| --- | --- | --- | --- |
| [ruff](https://docs.astral.sh/ruff) | 0.15.0 | MIT | Tylko lint/format podczas developmentu |
| [pytest](https://pytest.org) | 9.2.0 | MIT | Tylko testy |
| [pytest-xdist](https://github.com/pytest-dev/pytest-xdist) | 3.9.0 | MIT | Tylko testy (równoległe uruchamianie; zależność execnet, MIT) |
| [hypothesis](https://hypothesis.works) | 6.177.3 | MPL-2.0 | Tylko testy property-based. MPL-2.0 jest copyleftem plikowym — dotyczyłby tylko modyfikacji plików samej biblioteki hypothesis, których projekt nie modyfikuje. Ponieważ narzędzie to nie trafia do dystrybuowanego produktu, nie nakłada żadnych zobowiązań na kod aplikacji |

## Pakiet opcjonalny (Mentor AI)

`anthropic` 2.24.0 (`requirements-ai.txt`, Apache-2.0) — oficjalny SDK do API
Claude. Instalowany tylko na życzenie; aplikacja działa bez niego. Zależności
tranzytywne nie były osobno audytowane — przed dystrybucją z wbudowanym SDK
sprawdzić ich licencje (`pip-licenses`).

Lokalny mentor AI: modele Bielik 11B i 4.5B v3.0 Instruct (SpeakLeash i ACK
Cyfronet AGH), Apache-2.0 według kart modeli na Hugging Face (sprawdzone
2026-12-23). Nie są dołączone do aplikacji; `przygotuj_ai.ps1` pobiera je przez
Ollamę. Modele zastępcze (np. `llama3.2:3b`) mają własne licencje.

## Dane pogodowe

Pliki `data/pogoda_baltyk_*.csv` zawierają godzinowe dane Hs i wiatru (10 m i 100 m) dla
środka farmy (55,0 N, 16,9 E) za lata 2023–2025, pobrane z Open-Meteo (Marine API
i Historical Weather API; reanaliza ERA5, Copernicus/ECMWF). Licencja danych:
CC BY 4.0 — wymagana atrybucja „Weather data by Open-Meteo.com”. Darmowy
dostęp do API Open-Meteo jest przeznaczony do użytku niekomercyjnego; przed
sprzedażą aplikacji sprawdzić warunki (plik CSV jest wbudowany w aplikację,
ale dane pobierano z API).

## Wniosek prawny (stan na dzień sprawdzenia)

Żadna z bibliotek wykorzystywanych w ścieżce uruchomieniowej (runtime) nie
wymaga: (a) ujawnienia kodu źródłowego aplikacji, (b) licencjonowania
aplikacji na tych samych warunkach (brak "strong copyleft" typu GPL/AGPL),
ani (c) opłat licencyjnych za redystrybucję. Wymagane jest jedynie zachowanie
niniejszych informacji o licencjach i prawach autorskich w dystrybuowanym
pakiecie (np. w folderze `dist/` obok pliku .exe) oraz w dokumentacji.

**Zalecenie:** przy każdej aktualizacji `requirements.txt` należy ponownie
zweryfikować licencje nowych/zaktualizowanych zależności (np. `pip-licenses`
lub ręcznie `pip show <pakiet>`), ponieważ niektóre pakiety zmieniają licencję
między wersjami.
