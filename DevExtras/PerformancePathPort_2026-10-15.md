# Performance vs master: finalny port pathfindingu

W jednym zbiorczym porównaniu gry finalny `performance` skrócił średnią pełnej rundy z **70.38 do 36.69 s**, czyli o **33.69 s (47.9%)**.

## Przeniesione zmiany

| Commit na performance | Zmiana |
|---|---|
| e34781e1d | Minimum maksymalnego ruchu grupy liczone raz wewnątrz zapytania o ścieżkę |
| 72b1cafe2 | Ponowne użycie obu wyników heurystyki dla tej samej odległości w jednym zapytaniu |

Obie zmiany są niezależne od tierów, localEconomy i nowej gospodarki. Nie zmieniają wzoru heurystyki ani reguł dostępności pól. Nie przeniesiono odrzuconego eksperymentu z pomijaniem ofert AI: mógł pomijać losowania. Każdą optymalizację można osobno cofnąć.

## Wyniki

| Miara | Master | Performance finalny |
|---|---:|---:|
| Cała runda: średnia | 70.38 s | 36.69 s |
| Cała runda: mediana | 69.92 s | 35.79 s |
| Mierzone zakresy C++: średnia root | 68.26 s | 34.67 s |
| Pamięć prywatna: średnia próbek | 1365.6 MiB | 1369.5 MiB |
| Pamięć prywatna: najwyższa próbka | 1453.0 MiB | 1432.5 MiB |
| Working set: najwyższa próbka | 1503.9 MiB | 1473.8 MiB |
| Pełna rekalkulacja (poza czasem tury) | 23.92 s | 13.38 s |

Pamięć jest zbliżona: średnia prywatna wzrosła o 3.9 MiB, a najwyższa próbka spadła o 20.5 MiB. To dane całych przebiegów gry, nie rozmiar nowego cache. Kontekst heurystyki ma 208 bajtów na stosie zapytania, nie alokuje pamięci na stercie i znika po powrocie z funkcji.

| Element | Master | Performance finalny |
|---|---:|---:|
| Ruchy / decyzje AI, na turę | 59.21 s | 27.09 s |
| Pathfinding, na turę | 43.49 s | 13.18 s |
| Heurystyka: szacunkowy czas na turę | 4.364 s | 0.683 s |
| Heurystyka: czas próbkowanego wywołania | 162.0 ns | 76.1 ns |
| Liczba zapytań o ścieżkę, łącznie | 505646 | 305905 |
| Liczba wywołań heurystyki, łącznie | 242464545 | 80813238 |

Zakresy C++ są zagnieżdżone: nie sumować ich jako osobnych kosztów. Heurystyka jest próbkowana co 256 wywołań; wynik obejmuje narzut odczytu zegara i nie stanowi pomiaru nieinstrumentowanej funkcji. Główną miarą całej rundy jest interwał pomiędzy callbackami BeginGameTurn, bez zapisywania fingerprintu na jego końcu. W C2C ten callback jest wywoływany na wejściu końca tury, przed incrementGameTurn; zachowano oryginalne etykiety tur z hooka.

## Wspólne tury

| Tura | Master | Performance |
|---|---:|---:|
| 744 | 51.39 s | 38.57 s |
| 745 | 75.43 s | 37.37 s |
| 746 | 51.20 s | 31.46 s |
| 747 | 69.92 s | 32.32 s |
| 748 | 82.15 s | 34.98 s |
| 749 | 63.90 s | 35.50 s |
| 750 | 65.05 s | 39.56 s |
| 751 | 81.99 s | 44.65 s |
| 752 | 92.37 s | 35.79 s |

Powyższa tabela przedstawia pełne interwały rundy, zgodne ze średnią w pierwszej tabeli. Surowe interwały znajdują się w turn-times.tsv.

## Metoda i ograniczenia

- Jeden zbiorczy test: po 12 rund na wariant, bez dodatkowych prób gry pomiędzy portami. Po pominięciu niepełnej rundy 742 i rozruchowej 743 porównano dziewięć wspólnych tur 744–752.
- Snofru Atomic, Standard 124×200, 73 miasta i 3863 jednostki na starcie. Wymuszone AIAutoPlay obejmuje również aktywną cywilizację człowieka (44 miasta), więc nie jest to uniwersalny procent dla każdego zwykłego końca tury.
- Master: cdfe6d817a1aaa1ddd40a87130bd740dd7ee9312. Performance: 72b1cafe23ca3fd0d0fc192f015897540f830f6f. Wykorzystano wspólne XML/Python mastera; nie ma różnic Assets między tymi branchami.
- Ten sam kompilator VC71 i ustawienia Release/O2. W obu DLL identyczne lekkie liczniki; brak szczegółowego starego profilera AI. Podczas pomiarów nie działały kompilatory ani testy obciążające CPU.
- Każda próba rozpoczęła się od rzeczywistego pełnego CvGame::recalculateModifiers, potwierdzonego przez natywny log i recalculation.tsv. W obu użyto tej samej kopii sejwa i seedów po rekalkulacji.
- Początkowy fingerprint gry jest identyczny. Później fingerprinty się rozchodzą, a liczba zapytań o ścieżkę jest różna. **47,9% to obserwowany wynik całego brancha performance w tej próbie, nie wyizolowany zysk dwóch ostatnich zmian ani gwarancja identycznego obciążenia AI.**
- Pamięć procesu próbkowana co dwie sekundy, w tych samych steady turach. Szczyt próbki może nie obejmować bardzo krótkiego skoku użycia pamięci.
- Native root obejmuje tylko zewnętrzne zakresy mierzonego C++; dlatego jego średnia jest niższa od pełnego interwału rundy.
- Oba przebiegi bez crasha i bez wpisów PythonErr. Native regresje: po 576 tys. porównań rzeczywistych starych/nowych funkcji dla kolejnych portów, bez różnic; nested/disabled/fresh contexts, cross-TU identity, zerowy ruch i kolizje kluczy.
- Wyłączone zapisy natywne, Python autoSave i load-time WB snapshot. Oryginalna instalacja/INI przywrócone przez finally; inwentarze i sumy kontrolne zapisów użytkownika identyczne przed/po każdej próbie. Nie użyto ALTROOT ani przenoszenia zapisów.
- Poprawiono wyłącznie etykietę wariantu w obu manifestach po wykryciu kolizji nazwy zmiennej z pętlą kopiowania logów. Pierwotne manifesty zachowano jako manifest-before-label-correction.json; czasy, hashe DLL/sejwa i commity nie zmieniły się. Launcher ma już tę poprawkę.

## Artefakty i odtworzenie

- DevExtras/PerformancePathPort_2026-10-15.json: zestawienie wraz z manifestami.
- Lokalny katalog Build/PerformancePathPort_2026-10-15: master-run-01, performance01, źródła obu DLL i logi kompilacji. Surowe logi i kopie wejścia nie są commitowane.
- Tools/PreparePathPortBenchmark.py przygotowuje oddzielne snapshoty master/performance z tym samym overlayem pomiarowym; --output-root musi wskazywać nowy katalog, --toolchain-root katalog zależności.
- Dla każdego snapshotu: FBuild -config benchmark.bff -j8 -graphdb ../Build/PathPort.fdb Release-build, uruchamiany z Sources.
- Tools/RunPathPortBenchmark.ps1 uruchamia obie próby kolejno na normalnym profilu z ochroną sejwów. Repository wskazuje snapshot danego brancha, AssetRepository snapshot mastera, Dll jego Build/Release/CvGameCoreDLL.dll. Druga próba używa ReferenceDirectory pierwszej.
- Tools/AnalyzePathPortBenchmark.py porównuje wspólne tury i sprawdza rekalkulację, seedy, hash wejścia, PythonErr i zachowanie inwentarza zapisów.
