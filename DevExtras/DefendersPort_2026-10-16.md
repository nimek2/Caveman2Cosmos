# Defenders: port do performance i porównanie pięciu wariantów

## Wynik

Port zawiera wyłącznie dwa zachowane ograniczenia wyszukiwania: istniejący
limit `iMaxPath` dla szukania wsparcia miast oraz limit wynikający ze ścisłej
punktacji fortów. Nie przeniesiono odrzuconych zmian liczenia obsady, cache'u
obsady, nowej gospodarki ani korytarzy drogowych routeRev. XML nie zmieniono.

W tym przebiegu **nie potwierdzono poprawy czasu całej tury performance**:
35,680 → 36,105 s, czyli **+0,425 s (+1,19%)**. Sam czas Pathfindera spadł
z 12,551 do 12,112 s/turę, ale liczba zapytań wzrosła i dalszy przebieg AI
jest inny. To port do oceny i łatwego cofnięcia, a nie potwierdzona poprawa
całej tury na tym sejwie. W routeRev wcześniej zaobserwowano 8,40% poprawy
całej tury; nie wolno przenosić tego procentu na inny branch.

## Zestawienie ze wspólnych tur 744–750

„Przed/po” oznacza tu zmiany Defenders, nie wszystkie historyczne optymalizacje.
Jedyny nowy test gry to `performance po`. Pozostałe cztery wiersze pochodzą
z wcześniej zebranych logów. Ponownie obliczono ich statystyki dla wspólnego
zakresu siedmiu pełnych tur; nie uruchamiano ponownie mastera ani routeRev.

| Wariant | Średnia tura | Private: średnia | Private: szczyt | Working set: szczyt |
|---|---:|---:|---:|---:|
| Master | 65.576 s | 1350.85 MiB | 1377.29 MiB | 1415.61 MiB |
| Performance przed Defenders | 35.680 s | 1355.60 MiB | 1389.75 MiB | 1427.64 MiB |
| Performance po Defenders | 36.105 s | 1369.45 MiB | 1445.43 MiB | 1490.24 MiB |
| routeRev przed Defenders | 33.554 s | 1325.43 MiB | 1353.73 MiB | 1377.85 MiB |
| routeRev po Defenders | 30.734 s | 1337.19 MiB | 1363.21 MiB | 1389.12 MiB |

W starszym raporcie master miał średnią 70,38 s, a performance 36,69 s:
tam uwzględniono dziewięć tur 744–752. Powyższe średnie dotyczą 744–750,
aby wszystkie pięć wierszy obejmowało te same interwały. Również próbki
pamięci przefiltrowano do tego samego zakresu.

| Para | Różnica czasu po minus przed | Interpretacja |
|---|---:|---|
| Performance | +0,425 s (+1,19%) | Brak potwierdzonego przyspieszenia całej tury |
| routeRev | −2,820 s (−8,40%) | Obserwowana poprawa w historycznej próbie moda |

## Poszczególne tury

| Tura | Master | Performance przed | Performance po | Mod przed | Mod po |
|---|---:|---:|---:|---:|---:|
| 744 | 51.392 s | 38.573 s | 33.274 s | 35.521 s | 27.513 s |
| 745 | 75.427 s | 37.366 s | 37.561 s | 41.293 s | 40.467 s |
| 746 | 51.202 s | 31.461 s | 34.416 s | 32.496 s | 32.654 s |
| 747 | 69.918 s | 32.319 s | 32.648 s | 32.705 s | 32.247 s |
| 748 | 82.146 s | 34.981 s | 34.453 s | 26.390 s | 25.981 s |
| 749 | 63.901 s | 35.502 s | 38.440 s | 39.044 s | 31.837 s |
| 750 | 65.049 s | 39.557 s | 41.941 s | 27.427 s | 24.440 s |

## Koszt zakresów w performance

| Miara | Przed | Po |
|---|---:|---:|
| Ruchy / decyzje AI, na turę | 26.570 s | 26.772 s |
| Pathfinder, na turę | 12.551 s | 12.112 s |
| Heurystyka, szacunek próbkowany, na turę | 0.664 s | 0.602 s |
| Zapytania o ścieżkę przez 7 tur | 237550 | 249124 |

Czas Pathfindera spadł o około **0,439 s/turę (3,49%)**, przy wzroście
liczby zapytań o około **4,87%**. Zakresy są zagnieżdżone; nie sumować ich.
Nie jest to pomiar dokładnie tej samej pracy AI.

Private memory wzrosła średnio o **13,85 MiB**, a najwyższa próbka o
**55,68 MiB**. Nie dodano trwałego cache'u ani pól sejwa; te liczby dotyczą
całych rozgrywek i nie dowodzą, że taki rozmiar ma nowa struktura danych.
Nie wykazano oszczędności pamięci na tym przebiegu.

## Testy i metoda

- `Test/DefendersPathLimitRegression.py`: VC71, 2 005 002 porównania
  punktacji fortów, ścisłe remisy, zero, INT_MAX i wariant bez diagnostyki.
  Audyt całego CvUnitAI.cpp dopuszcza wyłącznie dwa przeniesione limity.
  `AI_guardCityMinDefender`, pełne liczenie obsady i doliczanie posiłków
  pozostały identyczne z bazą performance.
- Snofru Atomic, mapa 124 × 200, 73 miasta i 3863 jednostki na wejściu.
  Wszystkie pięć wariantów ma ten sam hash sejwa i początkowe seedy
  MapRand/SorenRand. Pominięto częściową turę 742, rozruchową 743 i ostatni
  niepełny interwał. „Cała tura” to granice BeginGameTurn, nie suma liczników.
- Nowy test performance: 10 rund po pełnej rekalkulacji DLL w **13,083 s**.
  Rekalkulacja poza średnią tur. Brak crasha i wpisów PythonErr.
  Launcher przywrócił pliki moda/INI i potwierdził niezmienione sejwy.
- Master i obie wersje performance: te same XML/Python mastera, VC71/O2
  i identyczny lekki overlay PathPortTiming. Kompilacja zakończona poprawnie.
  Nie uruchamiano kompilatorów ani testów obciążających CPU podczas rozgrywki.
- routeRev pochodzi z osobnej serii i używa dokładniejszego obserwatora.
  Tabela jest historycznym zestawieniem, nie jednym kontrolowanym testem
  wszystkich pięciu wariantów. Oba porównania przed/po mają różne dalsze
  fingerprinty gry. Osobne sesje i zmiana decyzji AI ograniczają wnioskowanie
  o czystym koszcie pojedynczej poprawki.

## Źródła i odtworzenie

- Baza brancha performance: `dd537f9696e55a337c317ecd44cca9521a3c2d9d`.
  Starszy test wykonano na kodzie `72b1cafe2`; od niego do bazy zmienił się
  wyłącznie raport, nie Sources ani Assets.
- Git tree `Sources` testowanego portu: `259879e42031bb61a4d76bcc6c4d156644cc7f27`.
- Testowany kod portu: `f3737db5be28ed6b37412cad2b2c2bb70ea00230`.
  Po teście uzupełniono ten sam commit o raport i narzędzie zestawienia;
  kod silnika i test natywny są identyczne z testowanym snapshotem.
- Nowe logi: `Build/PerformanceDefenders_2026-10-16/performance-defenders-01`.
- Kompilacja: `Build/PerformanceDefenders_2026-10-16/build-performance-defenders.log`.
- Master / stare performance: `Build/PerformancePathPort_2026-10-15/`
  katalogi `master-run-01` oraz `performance01`.
- Mod przed / po: `Build/Defenders_2026-10-16/` katalogi
  `defenders-control-01` oraz `defenders-final-after-revert-01`.
- Pełne dane zestawienia: `DevExtras/DefendersPort_2026-10-16.json`.
- Narzędzie: `Tools/AnalyzeDefendersPort.py`; przyjmuje pięć katalogów
  przez `--master`, `--performance-before`, `--performance-after`,
  `--mod-before`, `--mod-after` oraz plik `--output`. Sprawdza rekalkulację,
  błędy Pythona, sejwy, seedy i wspólne pełne tury przed obliczeniem statystyk.
- Build snapshotu: `Tools/PreparePathPortBenchmark.py`, potem
  `FBuild -config benchmark.bff -j8 -graphdb ../Build/PathPort.fdb Release-build`.
  Gra: `Tools/RunPathPortBenchmark.ps1` z tym samym AssetRepository i
  ReferenceDirectory starego performance. Benchmark ma wyłączone zapisy;
  nie jest DLL do zwykłej rozgrywki.
