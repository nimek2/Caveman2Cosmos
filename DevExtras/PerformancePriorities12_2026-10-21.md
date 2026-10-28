# Performance: port oceny garnizonu i zadowolenia — 21.10.2026

Port na `performance`: **`2d54b94ba4f42641a3f4fb394f7569507607b1b6`**. Baza: `1016e0cde43f9ad068e8522b24fa94bbf45479b4`. Źródło: `e1fe4178d` z `routeRev`.

Dwa nowe przebiegi po 12 tur. Na wspólnych turach 2015–2020: **75.139 → 65.343 s/turę**, zmiana pomiaru -13.04%. Agregat faz C++: **67.759 → 60.189 s** (-11.17%).

## Zakres portu

- Dwa rzeczywiste ciała metod `AI_isAdequateHappinessMilitary` i `getGarrisonStrength`: jeden przegląd stosu dla zadowolenia, pominięcie domyślnego zapytania bez wojskowego zadowolenia, jedno rozwiązanie miasta na ocenę garnizonu. Bez nowego cache’u ani stanu przechowywanego między wywołaniami.
- Zachowano kolejność sumowania, zaokrąglenia, filtrowanie, wynik dla odłączonego miasta i ujemne przesunięcia liczby obrońców. Nie dodano filtrowania martwych jednostek tam, gdzie stara suma go nie miała.
- `86725b743`, czyli zwarte odczyty Multiple Improvements, **nie dotyczy tej gałęzi**: Performance nie ma `CvPlotAdditionalImprovements.cpp` ani tego kosztu. Nie przenoszono samej funkcjonalności modułu ani odrzuconych prób naval/threat.
- Test `Test/GarrisonScanRegression.py`, z bazą wskazującą poprzedni HEAD Performance: **260 000 zgodnych decyzji rzeczywistych starych/nowych metod C++**. Kontrolowane odwołania do miasta 4 030 492 → 40 000; liczby z fixture nie są prognozą przyspieszenia gry.

## Pomiar pary Performance

| Miara, sekundy/turę | Przed | Po |
| --- | ---: | ---: |
| Cała tura, wall | 75.138735 | 65.342504 |
| Mediana wall | 75.908844 | 64.139953 |
| Agregat faz C++ | 67.759418 | 60.188655 |
| DEFENDERS / TOTAL | 12.704730 | 11.348184 |
| DEFENDERS / GUARD | 4.959572 | 4.537317 |
| DEFENDERS / GUARD, czas własny | 1.822118 | 1.646669 |
| ATTACK_SEA / TOTAL | 14.559814 | 12.522877 |
| PATH, wszystkie role | 14.177142 | 12.507761 |
| REACHABLE, wszystkie role | 7.114257 | 6.343113 |

Niezmienione zakresy też mają inne czasy: suma PATH **14.177 → 12.508 s**, REACHABLE **7.114 → 6.343 s**. Nie wyizolowano przyczyny tej zmienności. Obserwowanego spadku całej tury o 13.04% nie należy traktować jako udowodnionego przyspieszenia tych dwóch metod. Ich poprawność potwierdza test C++, a wynik całej gałęzi jest dodany do zestawienia.

Private Bytes: średnio **1438.51 → 1466.27 MiB**, maksimum **1451.12 → 1501.55 MiB**. To pamięć całego procesu; różnic nie przypisujemy automatycznie tej zmianie.

Zgodne częściowe fingerprinty: **6/6**. Różniące się pary liczników wywołań role/scope: **0**. Fingerprinty nie obejmują pełnego stanu świata. Jedna para przebiegów nie wyznacza uniwersalnego zysku ani nie przypisuje całej zmiany czasu wall dwóm zmienionym metodom. Zakresy są zagnieżdżone — nie należy ich dodawać do sum ról.

| Tura | Przed | Po |
| --- | ---: | ---: |
| 2015 | 76.498184 s | 63.534515 s |
| 2016 | 83.126190 s | 69.366791 s |
| 2017 | 75.506165 s | 64.517883 s |
| 2018 | 71.057404 s | 63.615082 s |
| 2019 | 76.311523 s | 67.258728 s |
| 2020 | 68.332947 s | 63.762024 s |

### Wrażliwość na zakres tur

| Okno wall | Przed | Po | Zgodne częściowe fingerprinty |
| --- | ---: | ---: | ---: |
| Główne 2015–2020 | 75.139 s | 65.343 s | 6/6 |
| Rozszerzone 2015–2023 | 72.171 s | 66.313 s | 9/9 |
| Końcowe 2021–2023 | 66.235 s | 68.254 s | 3/3 |

Na końcowych trzech turach kierunek różnicy się odwraca. To dodatkowy powód, by nie deklarować stabilnego zysku 13% z portu. Nie zmieniamy po fakcie głównego okna: pokazujemy pełną wrażliwość obok niego. Redukcję pracy w kodzie i zgodność wyników potwierdza test rzeczywistych metod; sam ten pomiar nie izoluje wielkości przyspieszenia w grze.

## Zestawienie z istniejącymi pomiarami

Wspólne etykiety tur 2015–2020. Tylko dwie nowe pozycje Performance tworzą tu bezpośrednią kontrolowaną parę. Historycznych wersji nie uruchamiano ponownie. Nasz mod ma inne reguły, assety, sondy i wariant dużego zapisu; porównanie między gałęziami jest orientacyjne.

| Wersja | Commit | Wall s/turę | Agregat C++ s/turę |
| --- | --- | ---: | ---: |
| Performance, stary pomiar topology | `75a8c6948` | 69.665950 | 63.735040 |
| Performance po dawnych trzech seriach | `cdeb3eec6` | 65.511803 | 59.351365 |
| Performance, nowa baza z portem sortie | `1016e0cde` | 75.138735 | 67.759418 |
| **Performance, nowy port garnizonu** | `2d54b94ba` | **65.342504** | **60.188655** |
| Nasz mod, poprzedni retained sortie | `dad4dadf0` | 45.574420 | 43.420900 |
| Nasz mod, baza ostatniej serii | `afeed96c9` | 54.511279 | 44.977226 |
| Nasz mod, ostatni retained | `e1fe4178d` | 52.900907 | 43.485742 |

## Protokół i integralność

- Performance używa swojego dotychczasowego dużego wejścia `Build/CrashInvestigation_2026-10-17/reproduction.CivBeyondSwordSave`, SHA256 `80AA972E055F464057BD9A2150B36135D3194E7ACF282D34D0DCD55F248EEA3B`. To wariant zgodny z bazowymi regułami; wejście ostatnich prób routeRev miało SHA256 `0F59194D63DA682B9423837996C28BFD6DC2ED16325DC829629449FFAF1ADBE8`.
- Identyczne ziarna pary Performance: `761463175`, `968759525`; pełna rekalkulacja przed zegarem, 12 odstępów 2013–2024. Główne okno 2015–2020 pomija rozruch i rozgrzewkę; rozszerzone 2015–2023 jest w JSON.
- Identyczne XML/modules/Python, zachowany hook benchmarku, 58 ról AI, próbkowanie carrier 1/256 oraz sondy geografii i faz gracza. Nagłówki sond mają identyczne hashe. Bez dodatkowych sond specyficznych dla gameplay routeRev. Kompilacja nie nakładała się na grę.
- Diagnostyczna kompilacja bazowa 1m49.6s, po zmianie 1m51.6s. Reużyto istniejących obiektów; w każdej przebudowano jedną jednostkę unity. Zależności FASTBuild w jawnym `performance-priorities.fdb`, z odzyskanym wyłącznie polem własnej lokalizacji poprzedniego grafu.
- Oba przebiegi: po 12 odstępów, pełna rekalkulacja i no-save potwierdzone; oryginalne **2 zapisy** oraz wejściowy save zachowały nazwy i SHA256. Przywrócono i sprawdzono **693 / 693 plików instalacji/INI**. Końcowe sprawdzenie porównuje instalację także z oryginałami pierwszego przebiegu.
- PythonErr pusty, sprawdzone logi bez tracebacków; próbkowane kontrole carrier i geografii: zero rozbieżności. Produkcyjne ciała dwóch metod są zgodne z testowaną DLL. Nie instalowano wydania produkcyjnego ani nie tworzono ZIP-a.

Dane i audyt: `Build/PerformancePriorities12_2026-10-21/Comparison.json`; przebiegi `before-12`, `after-12`; przygotowanie i logi obok nich. Poprzednia seria na gałęzi routeRev: `DevExtras/AIPriorities12_2026-10-21.md`.

## Późniejszy port obrońców i okrętów

Port `a02d1b4c1`: [osobny pomiar Performance](PerformanceAIRetry_2026-10-21.md). Jeden nowy przebieg, 11 z 12 planowanych odstępów; ostatni utknął i nie został zaliczony. Główne 2015–2020: **66,765394 s/turę**, agregat C++ **61,958372 s**. Poprzedni wynik 65,342504 s jest wyłącznie odniesieniem historycznym. Instalację przywrócono; zapisy niezmienione. Gry nie ponawiano.
