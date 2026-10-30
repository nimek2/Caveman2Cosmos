# Rail Road Revolution — wdrożenie i pomiary (23.10.2026)

## Performance variant — 2026-10-30

On `performance`, railroad tile yields and improvement bonuses now follow local
`master`, including displayed yields and worker/AI build forecasts. The railway
is the yield-bearing route when both layers exist; the underlying road does not
add a second route bonus. Ordinary roads use master's neutral/friendly/open-border
permissions and the Enemy Route (Commando) ability. Commando is available again,
with its AI value and help restored; it does not grant access to another team's
rail speed. Independent route layers, team-only rail movement and rail-only units
remain. `RailRoadRevolution` itself is unchanged.

Regression: `Test/RailRoadMasterRulesRegression.py` compares production C++ with
master across 7,272 cases; logs: `Build/PerformanceRailRules_2026-10-30/`.
The original rules and measurements below describe the pre-adjustment module.

Kod `routeRev`: `77f079614`; samodzielny branch oparty na masterze: `RailRoadRevolution`, kod `ea615f7db`, baza `cdfe6d817`. Raport i paczki mogą mieć późniejszy commit dokumentacji.

## Reguły

- Natywny moduł z widoczną opcją **Map — Rail Road Revolution**, domyślnie włączoną w nowych grach. Wyłączenie zachowuje reguły mastera; to nie jest opcja przeznaczona do przełączania co turę.
- Dwie niezależne warstwy: zwykła droga oraz kolej. Railroad, Electric Railroad, Maglev, Vactrain, Gravity Train i Jumplane zastępują wyłącznie poprzednią kolej. Highway i tunel pozostają zwykłymi trasami.
- Wszystkie jednostki mogą korzystać z prędkości dróg niezależnie od właściciela i wojny. Zwykłe ograniczenia wejścia na terytorium i terenu pozostają. Szybkość kolei przysługuje wyłącznie jednostkom drużyny właściciela obu końców przejścia; stacja nie jest potrzebna do ruchu jednostek.
- W **routeRev** działające bramy kolejowe ograniczają przewóz fizycznych towarów. Przy ich braku transport korzysta z rzeczywistej drogi pod torami, jej tieru i zasięgu. Nie powstaje fikcyjne połączenie Highway. Samodzielny branch na masterze zachowuje gospodarkę mastera, która nie zawiera bram/tierów routeRev.
- Kolej nie daje premii do uzysków pól ani premii kolejowych do improvements. Premie rzeczywistej zwykłej drogi pozostają. Dotyczy to również prognozy różnic uzysków wykorzystywanej przez AI.
- Zwykłe drogi nie tracą możliwości budowy tylko dlatego, że odkryto kolej. Wycofywanie starej drogi na rzecz lepszej zwykłej drogi nadal działa.
- Czysta promocja Commando przestaje być dostępna przy włączonej opcji. Dostęp do kolei nadal zależy od drużyny; samo isEnemyRoute go nie przyznaje.
- AI wykorzystuje tani plan przydatnych połączeń własnych miast, osad i ujawnionych surowców. To heurystyka wyboru infrastruktury; legalność budowy i rzeczywiste trasy jednostek nadal sprawdza silnik.
- Stary zapis bez opcji proponuje jej włączenie i pełną rekalkulację. Istniejące tory zostają, pod nimi pojawia się najlepsza zwykła droga dostępna technologicznie (Highway, Paved Road lub słabsza). Neutralne stare tory dostają Paved Road. Nowa budowa kolei nie dodaje darmowej drogi.
- Plądrowanie kolei odsłania zachowaną drogę. Pełne kasowanie pola usuwa obie warstwy. Scenariusze WorldBuilder zapisują obie warstwy, także tory bez drogi pod nimi.
- Droga pod koleją ma oddzielny obiekt graficzny i informację w hoverze. Zapamiętana droga respektuje obserwacje drużyny; ukryta zmiana nie ujawnia nowego stanu. Wygląd nakładania obu modeli nie został potwierdzony wizualnie: narzędzie przechwytywania DX9 zwracało białą powierzchnię okna. Testy logiki i tur tego nie rozstrzygają.

## Testy i poprawki

Każda poniższa próba wewnętrzna wykonuje rzeczywiste wydzielone funkcje C++ kompilatorem VC2003 lub sprawdza rzeczywiste XML. To nie jest pełny test wszystkich kombinacji reguł gry.

| Test | Zakres |
|---|---|
| RailRoadRevolutionRegression.py | Settery/gettery warstw, migracja i exact import WorldBuilder; koszty ruchu; 100 000 zmian hashy; 2 000 losowych planów sieci |
| RailRoadFreightRegression.py | Rzeczywista geometria freight i lokalnych krawędzi: stacje, słabsza droga, zniszczenie torów, własność drużyny, opcja wyłączona |
| RailRoadVisibilityRegression.py | 20 000 zwykłych pól bez dodatkowej tablicy drużyn; brak wycieku wiedzy przez ukrytą zmianę drogi |
| RailRoadLookupRegression.py | 128 masek technologii, cache per team, unieważnienie i 5 mln odczytów |
| RailRoadObsolescenceRegression.py | Wszystkie 12 typów budowy tras; niezależny rozwój dróg, zmiana opcji i zachowanie authored XML |
| RailRoadMovementCacheRegression.py | Własna/obca/neutralna kolej, wspólna drużyna różnych właścicieli, zmiana drużyny; rzeczywisty fragment klucza movementCost |
| RailRoadBinaryLayoutRegression.py | Porównanie offsetów starych pól CvInitCore/CvPlot/CvRouteInfo w PDB DLL przed i po |
| Python 2.4 | Kompilacja CvWBDesc.py oraz RailRoadRevolution.py |

Obie wersje przeszły pełną kompilację Release. DLL benchmarkowe są osobnymi buildami z ograniczonym zapisywaniem i nie są DLL przeznaczonymi do zwykłej gry.

W pierwszej próbie największy zapis ujawnił błąd ABI nowej implementacji: pola wstawione w środek CvPlot/CvInitCore przesunęły offsety używane przez EXE. Naprawiono go przez umieszczenie nowych pól na końcu/paddingu i sprawdzono PDB: **żaden stary offset nie uległ zmianie**. Nieudanej próby nie użyto do pomiarów.

Osobno naprawiono klucz cache movementCost: natywne hashe właścicieli obu końców potrafią się skasować przez XOR. Teraz klucz rozróżnia dostęp do kolei własnej drużyny, więc odpowiedź dla własnych torów nie zastępuje odpowiedzi dla obcych.

## Pomiary w grze

Pełna rekalkulacja DLL przed każdą kampanią, Multiple Improvements i Multiple Resources włączone w obu wariantach, te same wejściowe kopie zapisów i seedy RNG. RRR włączone tylko po zmianie. Największy zapis: 108 × 200 pól, 125 miast, 12 626 jednostek, aktywny gracz Information. Snofru: 124 × 200 pól, 73 miasta, 3 863 jednostki, aktywny gracz Atomic.

Porównano tury 2015–2020 oraz 744–750. Ładowanie, rekalkulacja i tury rozruchowe nie są częścią średnich. Timery elementów są zagnieżdżone — nie należy ich sumować.

| Zapis | Przed | RRR final | Zmiana czasu | Private peak przed → po |
|---|---:|---:|---:|---:|
| Largest | 50.50 s | 54.50 s | +4.00 s (+7.91%) | 1503.5 → 1532.3 MiB |
| Snofru | 20.39 s | 19.18 s | -1.21 s (-5.93%) | 1447.8 → 1466.0 MiB |

Zmiana decyzji AI i zasad ruchu zmienia przebieg rozgrywki. Różnica całej tury jest praktycznym wynikiem tej próby, nie izolowanym kosztem nowej funkcji ani gwarantowanym przyspieszeniem każdej mapy.

Pierwszy pełny przebieg przed ostatnim rozdzieleniem klucza movementCost i poprawką dostępności zwykłych dróg: największy 50,50 → 50,70 s; Snofru 20,39 → 18,20 s. Wyniki końcowe wyżej są z najnowszego kodu.

### Zastosowane ograniczenia kosztu

1. Sprawdzanie warstw wejścia tylko dla jednostek, które mają specjalny wymóg trasy (`f5ac048d5`).
2. Najlepsza zwykła droga cache per drużyna, unieważniany przy odpowiednich zmianach (`417f81da6`).
3. Tablica zapamiętanych dróg tylko na polach z obserwowaną koleją, nie na wszystkich polach (`15c40b55e`).
4. Indeks samych route builds i współdzielony plan korytarzy zamiast ponownego skanowania wszystkich buildów dla każdego kandydata.
5. Wynik relacji road/rail obsolescence cache per route; zwykłe budowy bez obsolete route nie wchodzą w tę logikę.

Nie dodawano hierarchicznego pathfindera ani globalnego cache pełnych tras. Nie przenoszono niczego do brancha performance w ramach tego zadania.

### Pamięć

W routeRev CvPlot wzrósł z 640 do 648 bajtów: +8 bajtów na pole, czyli około 0,165 MiB na 21 600 pól. CvInitCore pozostał 408 bajtów, CvRouteInfo 436 bajtów. Osobno dochodzą tablice obserwacji tylko na polach z torami, obiekty grafiki oraz plan korytarzy (jeden bajt na pole w zachowanej bitmapie). Zmiana private peak procesu w tabeli obejmuje także zmieniony przebieg gry i grafiki; nie jest dokładnym rozmiarem samego modułu.

## Commity

| routeRev | Zmiana |
|---|---|
| 8b986a24e / 835ba822e | Merge modułu z mastera / pierwsza implementacja |
| 62cda928b | Bramy kolejowe dla freight i rzeczywisty fallback drogi |
| 3f3766870 | Niezależny zastany błąd XML: nieistniejący LARGE → BIG dla dwóch transportation hubs; tak samo poprawiony w bazie pomiarowej |
| f5ac048d5, 417f81da6, 15c40b55e | Ograniczenie zapytań, lookup per team, oszczędna pamięć obserwacji |
| c6a9395fc, 714cf1e7a | Migracja scenariuszy, erase i WorldBuilder z dwiema warstwami |
| 2018e91c7 | Naprawa ABI i automatycznych tras w centrach miast |
| 5b73828b9 | Zwykłe drogi nadal budowalne po odkryciu kolei |
| 77f079614 | Klucz movementCost rozróżnia własną i obcą kolej |

Źródłowy branch masterowego modułu: `835ba822e`, `624066d9c`, `93d9168c6`, `59077780c`, `ea615f7db`.

## Odtworzenie i bezpieczeństwo danych

Pełne artefakty: `Build/RailRoadRevolution_2026-10-23/`. `RunFinal.ps1` opisuje buildy, wejścia, zakresy i hooki; przy powtórzeniu trzeba nadać nowe nazwy katalogów wynikowych. Raporty `LargestFinalComparison.json` i `SnofruFinalComparison.json` zawierają pomiary każdej tury, role AI i pamięć.

Wynikowe kopie po rekalkulacji znajdują się w `after-large-final/recalculated.CivBeyondSwordSave` i `after-snofru-final/recalculated.CivBeyondSwordSave`. Zwykłe zapisy/autosave są zablokowane tylko w DLL benchmarkowych; jawne nowe kopie dopuszczono jedynie wewnątrz katalogu tej kampanii.

Każdy launcher potwierdził niezmienione SHA wejścia, inwentarz zapisów gracza i przywrócenie instalacji/INI. Nie przenoszono ani nie kasowano zapisów gracza. Zachowano pierwotne niezwiązane dirty changes i obie zabezpieczające je stashe.

Usunięto wyłącznie autoryzowane wygenerowane dane repack Memory: fixture oraz nieaktywną generację MemoryData, po kontroli przywróconych oryginalnych FPK. Branch Memory pozostaje. Audyt: `Build/RailRoadRevolution-cleanup-2026-10-23/`.

## Szczegółowe czasy robotników (timery nakładają się)

| Zapis / element | Przed | Final | Wywołania przed → final |
|---|---:|---:|---:|
| Largest / WORKERS/TOTAL | 0.8824 s | 0.5846 s | 177.7 → 121.7 |
| Largest / WORKERS/PATH | 0.4804 s | 0.2966 s | 2819.8 → 2277.8 |
| Largest / WORKERS/WORKER_ROUTE | 0.0512 s | 0.0330 s | 44.0 → 10.0 |
| Largest / WORKERS/CAN_BUILD | 0.0900 s | 0.0505 s | 54394.2 → 31606.0 |
| Snofru / WORKERS/TOTAL | 3.7941 s | 1.8624 s | 82.9 → 78.0 |
| Snofru / WORKERS/PATH | 3.5439 s | 1.5863 s | 3249.4 → 4378.4 |
| Snofru / WORKERS/WORKER_ROUTE | 0.0187 s | 0.0148 s | 7.6 → 4.0 |
| Snofru / WORKERS/CAN_BUILD | 0.0535 s | 0.0551 s | 12428.0 → 15276.4 |

| Zapis / faza | Przed | Final |
|---|---:|---:|
| Largest / ECONOMY_BATCH | 0.9854 s | 1.0125 s |
| Largest / TRADE_ROUTES | 0.0223 s | 0.0620 s |
| Largest / UPDATE_MOVES | 42.6772 s | 46.1399 s |
| Largest / CITY_TURN | 3.4508 s | 2.8283 s |
| Snofru / ECONOMY_BATCH | 0.6601 s | 0.5642 s |
| Snofru / TRADE_ROUTES | 0.0811 s | 0.1764 s |
| Snofru / UPDATE_MOVES | 14.6217 s | 13.1669 s |
| Snofru / CITY_TURN | 2.9119 s | 2.8536 s |

Koszt samego planu infrastruktury i trafienia lookup zwykłej drogi:

- Largest: plan 0.001042 s/turę; road lookup 99.9875% hits (360535/360580); bitmapa zachowana w chwili logowania do 21600 bajtów.
- Snofru: plan 0.000330 s/turę; road lookup 99.9889% hits (307319/307353); bitmapa zachowana w chwili logowania do 0 bajtów (VC2003 vector::clear zwalnia alokację; nie jest to szczyt pamięci planu w trakcie budowy).

SHA-256 zwykłych DLL Release (zapis w grze dozwolony):

- routeRev: `2819c9d15560f6ca69b54e84f5189c70157519104f6b96717db2264b493bc6bd`
- master module: `7ccab31747f9b22a779238045503e0a1342bdc49af96db99291ecaa70a459924`

Walidacja ponownego wczytania nowego zapisu: PASS: saved option, plot owners and both route layers match on all 805 railway plots before recalculation.

## Co odpowiada za różnicę na największym zapisie

Tura 2015 trwała 54,35 → 73,95 s; jej różnica stanowi około 3,27 s z 4,00 s zmiany średniej sześciu tur. Pozostałych tur nie pomijano: w pięciu kolejnych średnia różnica wynosi około +0,88 s. To nie dowodzi, że tura 2015 była kolejną turą rozruchową — pozostała w porównaniu.

Obsługa roli obrońców wzrosła 11,28 → 13,32 s, ich zapytania o trasę 12 808 → 30 856 na turę (2,16 → 3,25 s). Jednocześnie zmieniły się oceny ataków, załadunku i odwrotu. Timery tych metod nakładają się. Nie da się z tej jednej kampanii przypisać całej różnicy samemu kluczowi cache albo jednemu warunkowi. Najbardziej uzasadniony kolejny kandydat do osobnej pracy to ponowne decyzje obrońców po zmianie dostępności dróg, a nie sama budowa planu kolei (~1 ms).
