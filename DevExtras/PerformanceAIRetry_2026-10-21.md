# Performance: port obrońców i spokojnych okrętów — 21.10.2026

Port: **`a02d1b4c184afad3e2ebe42542f97f97d3517aa5`**, źródło `93f68127a`, poprzedni HEAD Performance `6792966c2` (kod jak `2d54b94ba`).

Jeden nowy przebieg aktualnego Performance: **11 ukończonych odstępów 2013–2023 z 12 planowanych**. Ostatni odstęp nie zakończył się: ponad 7 minut bez postępu tur przy aktywnym CPU. Zachowano minidump i zatrzymano wyłącznie własny proces; gry nie ponawiano. **Pełny przebieg nie został zaliczony; przyczyny zatrzymania nie ustalono**. Główne 2015–2020: **66.765 s/turę**, mediana 66.444 s, agregat faz C++ 61.958 s.

## Zakres

- Przeniesiono sortowanie pozycji obrońców, poprawną ocenę dotarcia w tej samej turze i pierwotną kolejność rozstrzygania remisów. Zwykłe pokojowe okręty bojowe po wyczerpaniu wcześniejszych zadań korzystają z istniejącego powrotu do miasta zamiast losowego patrolu. Korsarze, wojna/plany wojenne, ładunek i inne role zachowują reguły. Bez nowych pól trwałych/cache i bez przenoszenia modułów routeRev.
- Przed pomiarem przeszły testy rzeczywistych ciał metod Performance: 90 000 przypadków wyboru pozycji oraz 1280 stanów polityki morskiej. Kompilacja diagnostyczna przeszła; przebudowano jedną jednostkę unity i link, 1 min 20,093 s.
- Zgodnie z doprecyzowaniem użytkownika wykonano wyłącznie jeden pomiar gry aktualnego Performance. Pozostałe dane poniżej pochodzą z istniejących wcześniejszych wyników. Brak nowej kontroli przed portem.

## Wynik i wcześniejsze zestawienie

| Pomiar | Poprzedni Performance `2d54b94ba` | Aktualny Performance `a02d1b4c1` |
| --- | ---: | ---: |
| Wall, s/turę | 65.342504 | 66.765394 |
| Agregat C++, s/turę | 60.188655 | 61.958372 |
| DEFENDERS / GUARD, s | 4.537317 | 3.908472 |
| DEFENDERS / TOTAL, s | 11.348184 | 10.005357 |
| ATTACK_SEA / TOTAL, s | 12.522877 | 8.610681 |
| ATTACK_SEA / TOTAL, aktywacje | 3661.666667 | 1977.833333 |
| PATH wszystkie role, s | 12.507761 | 13.795671 |
| REACHABLE wszystkie role, s | 6.343113 | 5.345054 |
| Private mean, MiB | 1466.265865 | 1447.631856 |
| Private peak, MiB | 1501.554688 | 1466.343750 |

Rozszerzone 2015–2023: **66.874 s/turę**, agregat C++ 61.621 s. Ostatnie trzy tury: 67.093 s/turę.

Poprzedni Performance mierzył 65.343 s; różnica zapisanych średnich wynosi +2.18% (dłużej). To porównanie historyczne, nie izolowany pomiar skuteczności portu. Zmieniony AI i warunki wykonania wpływają na całą turę; nie wymagamy identycznych decyzji, jeśli nowe zachowanie jest logiczniejsze. Timery są zagnieżdżone i nie należy ich sumować.

| Tura | Aktualny wall |
| --- | ---: |
| 2015 | 71.800095 s |
| 2016 | 74.424377 s |
| 2017 | 66.406921 s |
| 2018 | 60.609497 s |
| 2019 | 60.871063 s |
| 2020 | 66.480408 s |

## Kontekst innych wcześniejszych wersji

| Wersja | Wall s/turę |
| --- | ---: |
| Master, dawny pomiar `cdfe6d817` | 217,754 |
| Performance po poprzednim porcie `2d54b94ba` | 65.342504 |
| **Performance po obecnym porcie `a02d1b4c1`** | **66.765394** |
| routeRev `93f68127a`, wcześniejszy pomiar | 53.635043 |

Między gałęziami różnią się zgodne wejścia i reguły gry; zestawienie ma charakter orientacyjny. Nie uruchamiano teraz mastera ani routeRev.

## Protokół i integralność

- Dotychczasowy duży save Performance: `Build/CrashInvestigation_2026-10-17/reproduction.CivBeyondSwordSave`, SHA256 `80AA972E055F464057BD9A2150B36135D3194E7ACF282D34D0DCD55F248EEA3B`. Ziarna `761463175`, `968759525`. Pełna rekalkulacja przed zegarem, nie jest dodana do średnich.
- Zachowano dotychczasowe sondy 58 ról/faz, bez dodatkowych sond i przełączników polityki z prób routeRev. Kontrola `masterPerformance` w logach potwierdza właściwą gałąź. Nie kompilowano ani nie wykonywano testów natywnych podczas pomiaru gry.
- Zweryfikowano 11 ukończonych odstępów, zgodność produkcyjnych metod z DLL, przywrócenie **693** plików instalacji/INI oraz niezmienność **2** zapisów gracza i wejścia. PythonErr pusty, sprawdzone logi bez tracebacków, kontrola carrier/geografii bez rozbieżności. Brak automatycznego odzyskiwania lub przenoszenia zapisów.
- Nie instalowano nowego wydania DLL na stałe i nie tworzono ZIP-a.

Pełne dane: [PerformanceAIRetry_2026-10-21.json](PerformanceAIRetry_2026-10-21.json). Logi, manifest i archiwum źródeł: `Build/PerformanceAIRetry_2026-10-21/performance-12` oraz `compiled`.

## Dodatkowy pomiar Snofru

Na osobną prośbę uruchomiono tę samą gotową DLL Performance na Snofru: **28,019697 s/turę** ze wszystkich 10 ukończonych odstępów 742–751; po pominięciu dwóch pierwszych: 30,712596 s/turę. Pełne 10/10, instalacja przywrócona i zapisy niezmienione. [Wynik i protokół](PerformanceSnofru_2026-10-21.md).

