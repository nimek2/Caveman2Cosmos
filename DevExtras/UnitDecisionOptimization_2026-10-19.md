# AI jednostek: trzy serie optymalizacji, 2026-10-19

Performance: 68.629 → 65.512 s/turę; 3.117 s mniej (4.54%).
routeRev: 43.818 → 41.729 s/turę; 2.089 s mniej (4.77%).

## Protokół

Największy sejw: 108×200 pól (21 600), WORLDSIZE_LARGE, aktywna epoka Information; po rekalkulacji 125 miast i 12 626 jednostek. Bez nowych testów mastera. Każdy nowy przebieg: pełna rekalkulacja DLL, identyczny plik wejściowy i początkowe seedy, dziewięć rozegranych rund. Porównano 2015–2020 (sześć tur); 2013–2014 to rozruch, 2021 pozostawiono jako kontrolną końcówkę autoplay.
Przed każdą serią wykonano testy wewnętrzne; po każdej serii wykonano osobny test w grze na Performance. Po ich ukończeniu przeniesiono trzy serie do routeRev w oddzielnych commitach, ponowiono testy wewnętrzne oraz wykonano świeżą parę testów w grze przed/po. Nie kompilowano podczas pomiarów gry.
Timery ról i faz są zagnieżdżone. STATUS, NUMERIC_DANGER, PATH i TOTAL nie sumują się do osobnych kosztów. PROMOTE TOTAL zawiera rekurencję: nie oznacza wyłącznego czasu samego przyznawania promocji. Osobne liczniki PROMOTE self i PROMOTION_VALUE pozwoliły odróżnić ten koszt od wyboru upgrade’ów i obrońców.
Wszystkie porównania dotyczą tej konkretnej próby, z włączoną identyczną diagnostyką. Podsumowania stanu graczy i spisy ról jednostek nie są pełnym checksumem wszystkich decyzji AI. Różnice między Performance i modelem ekonomii routeRev nie są izolowanym porównaniem pojedynczej funkcji.

## Całe tury i pamięć

| Wersja | Kod | Średnia tura | Mediana | Native turn | PrivateBytes średnio / szczyt MiB | WorkingSet szczyt MiB | Zgodne częściowe stany z bazą |
|---|---|---:|---:|---:|---:|---:|---:|
| baseline-large | `75a8c6948` | 68.629 s | 67.502 s | 62.596 s | 1437.71 / 1445.23 | 1439.91 | 6/6 |
| series1-large | `5d74bf2a2` | 68.013 s | 67.236 s | 61.945 s | 1441.22 / 1454.04 | 1444.34 | 6/6 |
| series2-large | `0364fef0d` | 67.506 s | 66.235 s | 61.129 s | 1437.54 / 1454.25 | 1447.10 | 6/6 |
| series3-large | `cdeb3eec6` | 65.512 s | 63.957 s | 59.351 s | 1444.82 / 1452.44 | 1446.64 | 6/6 |
| route-before-large | `0fd9ca2d0` | 43.818 s | 43.747 s | 40.208 s | 1433.41 / 1436.50 | 1423.80 | 6/6 |
| route-after-large | `05ff1e5cb` | 41.729 s | 42.101 s | 38.242 s | 1434.00 / 1436.89 | 1424.44 | 6/6 |

## Wrażliwość pomiaru routeRev

Główne porównanie nadal obejmuje wszystkie sześć tur. W 2020 różnica wyniosła 6,176 s, podczas gdy w pozostałych turach wynosiła 0,888–1,696 s. Również niezmienione fragmenty kodu miały wtedy wyraźnie inne czasy: np. morskie wyszukiwania geografii wykonały w obu próbach dokładnie 21 328 zapytań i 32 902 089 ekspansji, ale zajęły 6,862 wobec 5,752 s. Same te liczniki nie wskazują przyczyny różnicy (możliwe są m.in. efekty alokatora, lokalności danych i warunków wykonania). Nie przypisujemy całych 6,176 s bezpośrednio nowym warunkom AI.
Kontrolne przeliczenie bez 2020 daje 43.906 → 42.634 s, czyli 1.272 s / 2.90%. To analiza wrażliwości, nie zamiana głównego okna ani dodatkowy test. Potwierdzenie zysku w obsłudze upgrade’ów i AI_load pozostaje widoczne w osobnych timerach.

| Tura | routeRev przed | routeRev po | Różnica |
|---|---:|---:|---:|
| 2015 | 48.259 s | 47.371 s | 0.888 s |
| 2016 | 39.545 s | 38.335 s | 1.210 s |
| 2017 | 43.751 s | 42.055 s | 1.696 s |
| 2018 | 44.231 s | 43.261 s | 0.971 s |
| 2019 | 43.743 s | 42.147 s | 1.596 s |
| 2020 | 43.379 s | 37.203 s | 6.176 s |

## Serie i commity

| Seria | Performance | routeRev | Zmiana |
|---|---|---|---|
| 1 | `5d74bf2a2` | `e295d8878` | Podstawowy status linii wyszukiwany raz przy budowie indeksów XML. Obrażenia grupy obliczane tylko dla statusów leczenia i najwyżej raz w jednym wyborze statusu. |
| 2 | `0364fef0d` | `afc9089e1` | Istniejące uporządkowane listy linii promocji zamiast skanu wszystkich promocji w dwóch gałęziach legalności. Istniejące isBestDefender w pierwszym przebiegu upgrade’ów. Łańcuchy upgrade’ów czytane przez const reference zamiast kopiowania. |
| 3 | `cdeb3eec6` | `05ff1e5cb` | Osiągalność transportowca dopiero po filtrach cargo, rezerwacji i docelowej misji. Ścisła granica liczby tur wynikająca z aktualnego najlepszego wyniku. Dodatkowo odpowiedź o zagrożeniu współdzielona lokalnie do końca jednego wyboru statusu. |

W routeRev zachowano istniejące sprawdzanie wymaganego improvement przez hasImprovement, obejmujące dodatkowe warstwy. Dostosowano tylko bazę porównawczą testu do gałęzi; reguł moda nie zastępowano wariantem Performance.

## Koszt elementów

| Element, s/turę | Performance przed | Po 1 | Po 2 | Po 3 | routeRev przed | routeRev po |
|---|---:|---:|---:|---:|---:|---:|
| STATUS | 1.720929 | 1.678164 | 1.571479 | 1.598857 | 0.539974 | 0.429229 |
| AI_load | 2.313968 | 2.303971 | 2.314787 | 0.688318 | 0.663152 | 0.188217 |
| AI_doTurnUnitsPost | 1.782237 | 1.791262 | 0.640507 | 0.636165 | 0.728202 | 0.117757 |
| AI_doTurnUnitsPost self | 1.351154 | 1.367155 | 0.214421 | 0.211269 | 0.662286 | 0.056241 |
| AI_promote self | 0.130326 | 0.125135 | 0.126614 | 0.129230 | 0.009059 | 0.008853 |
| AI_promotionValue | 0.133689 | 0.129429 | 0.135473 | 0.132415 | 0.013827 | 0.014225 |
| AI_upgrade | 0.177329 | 0.179589 | 0.173538 | 0.172729 | 0.051166 | 0.045967 |

Największy potwierdzony zysk pochodzi z kontroli obrońcy w przebiegu upgrade’ów oraz ograniczenia szukania transportu. Mały zysk serii 1 w STATUS jest znacznie mniejszy od różnicy całej tury; nie przypisujemy jej całych 0,616 s. Dla lokalnego współdzielenia zagrożenia w serii 3 nie wydzielono wyraźnego dodatniego efektu czasowego: pozostaje małym ograniczeniem zbędnych wywołań, a nie deklarowanym źródłem przyspieszenia całej serii.
Pierwsze świeże rozbicie wykazało około 0,130 s wyłącznego AI_promote oraz 0,134 s AI_promotionValue na turę Performance. Wspólny wcześniejszy licznik 1,78 s obejmował znacznie więcej pracy. Nie dodawano z tego powodu rozbudowanego cache’u gotowych decyzji promowania.

## Testy wewnętrzne

- StatusSelectionRegression: 143 345 porównań podstawowych statusów, 4000 przebudów; odczyty obrażeń grupy 4 486 600 → 94 467.
- PromotionLineEligibilityRegression: 200 000 porównań w każdej z dwóch konfiguracji afflictions; zachowane NO_LINE, brak domyślnego statusu, powtórzone priorytety oraz kolejność pierwszego dopasowania.
- UpgradeChainReadRegression: 30 000 wykonań rzeczywistego selektora, identyczne wybory i seedy; alokacje list 29 673 → 0.
- BestDefenderMembershipRegression i UpgradeDefenderMembershipRegression: 80 000 zimnych/ciepłych porównań i 40 000 zmian obrażeń/pola; pełny przebieg upgrade’ów poza wskazanym zapytaniem pozostaje identyczny.
- LoadPreflightRegression: 24 000 rzeczywistych selektorów; wyznaczenia osiągalności 23 696 → 10 722, dokładne trasy 14 471 → 13 693, ten sam zwycięzca. Uwzględnia Size Matters, wszystkie filtry cargo, rezerwacje, załadunek na miejscu i remisy.
- LoadScoreBoundRegression: 12 374 046 porównań granicy oceny, zakres zerowy i nieograniczony.
- LoadSelectionRegression, LoadTransportCandidateRegression i LoadReservationsRegression: dodatkowe porównania pełnego selektora, 768 000 filtrów oraz 307 200 rezerwacji z rzeczywistym dawnym zapytaniem.
- StatusDangerReuseRegression: 4 000 000 porównań, 100 000 świeżych kontekstów gracza/zasięgu/zagrożenia. Brak utrzymywania odpowiedzi przez ruchy, aktywację statusu lub kolejne tury.
Wszystkie wymienione testy przeszły również po przeniesieniu do routeRev. Liczby z korpusów syntetycznych oznaczają redukcję wykonanej pracy, nie procent gwarantowanego przyspieszenia gry.

## Pamięć i bezpieczeństwo

Jedyna nowa trwała struktura gameplayu to vector z domyślnym statusem dla każdego statusu XML: 4 bajty × liczba statusów oraz obiekt vector/alokatora. Jest wspólna dla gry, nie powielana na miasta ani jednostki, i odbudowywana z istniejącą listą statusów po wczytaniu XML. Pozostałe zmiany używają istniejących indeksów i cache ocen albo zmiennych lokalnych jednego wywołania. Nie przechowują gotowych decyzji przez ruch/technologię/zmianę gracza.
W procesie Performance zaobserwowano różnicę średnich PrivateBytes +7.11 MiB i szczytu +7.20 MiB. Nie jest to rozmiar dodanego indeksu: proces obejmuje m.in. alokator i różnie obsadzane istniejące cache osiągalności. Dokładnej przyczyny całej różnicy nie izolowano. Powyższa tabela pokazuje pomiar procesu, nie ocenę wolnej przestrzeni adresowej ani obietnicę odsunięcia MAF.
Pełna rekalkulacja i kontrola integralności przeszły we wszystkich sześciu przebiegach. Launcher przywrócił pliki instalacji i INI; porównał hashe wejścia oraz inwentarz obserwowanych katalogów zapisów. Nie jest to pełny audyt wszystkich katalogów użytkownika. Oryginalnych sejwów nie przenoszono ani nie edytowano. Brak tracebacków Pythona; próbki poprawności istniejącego cache carrier i wspólnej geografii bez rozbieżności.
Zachowano niezwiązane lokalne zmiany w ScreenResolution.py i RunResourceOutputBalanceBenchmark.ps1.

## Historyczny kontekst

Wcześniejszy master `cdfe6d817`: 217,754 s/turę na tym największym sejwie. Obecny Performance: 3.324× krótszy czas oczekiwania, czyli tura krótsza o 69.91%. To porównanie historyczne całych wersji, nie zysk trzech dzisiejszych serii i nie nowy test mastera. Źródło: AIFollowupSerial_2026-10-19.md.

Pełne dane: UnitDecisionOptimization_2026-10-19.json. Surowe logi i testy: Build/UnitDecisions_2026-10-19. Odtwarzanie porównań: Tools/ReportUnitDecisionSeries.py (PerformanceFinal.json i RouteFinal.json w katalogu kampanii).
