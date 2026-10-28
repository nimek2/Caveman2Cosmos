# Port czterech pakietow do performance — 2026-10-16

Baza: `1285cea7e296accc297c8b08f0d64b9067dba5c4`. Cztery osobne commity.
Bez zmian gospodarki, XML, LocalEconomy ani dodatkowych trwalych cache.

1. Properties (`ed6f968a4` z routeRev): aktywne promocje i BuildUp,
   osobna mobilna skutecznosc, miasta z dodatnia potrzeba, zachowanie
   stanowiska przy remisie, ponowne wykorzystanie trasy oraz odroczony flood
   dla budowy przez kontrolery properties. ID i wagi pochodza z XML.
   Weryfikacja natywna: PropertyControlOptimizationRegression.py.

Pomiar zbiorczy calej tury i pamieci po wszystkich czterech pakietach.

2. Robotnicy (`5b2b72bb5`): odsiew slabych propozycji przed legalnoscia,
   naprawiony zastepczy cel, ograniczenia liczby tur i obsady oraz odsiew
   przegrywajacych relokacji. Przeniesiony minimalny pomocnik granic.
   Pominieto lokalny short-circuit zalezy od wczesniejszych zmian dodatkowych
   warstw improvements w routeRev; performance zachowuje te lokalne zasady.
   Testy: WorkerSelectionOptimizationRegression oraz WorkerImprovementPathLimitRegression.

3. Obroncy (`be4ab819a`): odsiew niemozliwych zwyciezcow przed trasa,
   wczesny filtr wlasnych posterunkow, brak skanu przy zerowych licznikach
   oraz blizsze forty najpierw. Remisy zachowuja dawny indeks mapy.
   Dopasowanie do bazowego getImprovementType i jednej warstwy improvements.
   Nie przenoszono diagnostycznych makr PathOpportunityPerf.
   Pelne liczenie garnizonu i szerokie drzewo miast pozostaja.
   Testy: DefenderCandidateRegression oraz DefendersPathLimitRegression.

4. Osiagalnosc (`d80a7b1d0`): chwilowa bitmapa zaakceptowanych pol i dwa
   ponownie uzywane fronty zamiast rekurencji. VC71 zachowuje pojemnosc przez
   erase, nie clear. Kolejnosc hash_map, metadane, widocznosc, konce sciezek,
   klucze i waznosc cache pozostaja bez zmian. Brak nowych trwalych pol.
   Test ReachableExpansionRegression porownuje rzeczywiste kontenery i
   callbacki; w porcie nie uruchamiamy syntetycznych pomiarow wydajnosci.

## Zbiorczy wynik gry

Przeniesiono cztery pakiety do czterech osobnych commitów. Źródła użyte
w DLL: 23077aa75fc5c53f431c7941a1eef50da5c7af12. Raport i narzędzia dołączone przez amend do czwartego commita;
produkcyjne Git bloby wskazane w JSON są identyczne ze źródłami testowanej DLL.
Wcześniejsze trzy commity: `129e4ea4ab`, `36623a08b9`, `09daf0cb63`.

Jeden nowy zbiorczy test gry, bez osobnych prób wydajności pakietów.
Pełna kompilacja Release, prawdziwa rekalkulacja DLL, osiem rund na kopii
Snofru Atomic (Standard 124×200, start 73 miasta / 3863 jednostki).
Porównanie 744–748, bez tury rozruchowej 743 i niepełnych interwałów brzegowych.
Te same ziarna i hash wejścia. Master, stare performance i ostatni routeRev
z istniejących pomiarów; nie uruchamiano ich ponownie.

| Wersja | Średnia s/turę | Mediana s | Private MiB średnia / szczyt | Working set MiB średnia / szczyt |
|---|---:|---:|---:|---:|
| Master — wcześniejszy pomiar | 66.0169 | 69.9179 | 1344.53 / 1367.56 | 1378.89 / 1401.83 |
| Performance przed czterema pakietami | 29.8234 | 28.8330 | 1346.46 / 1372.05 | 1377.71 / 1407.25 |
| Performance po czterech pakietach | 26.8854 | 25.8704 | 1348.99 / 1380.55 | 1386.72 / 1421.65 |
| routeRev — ostatnia wersja | 27.2421 | 24.6299 | 1306.26 / 1336.89 | 1349.44 / 1381.60 |

Performance przed → po: **+2.9380 s oszczędności (+9.85%)**.
Master → performance po: **+39.1315 s oszczędności (+59.27%)**.
routeRev względem performance po: **+0.3567 s/turę różnicy** (dodatnie oznacza wolniej).
Zgodność częściowych fingerprintów performance przed/po: 0/5.

To jedna seria na tym sejwie. AI może wykonywać inne ruchy; suma zysków
pojedynczych pakietów nie wynika z tej tabeli. Obecny lekki obserwator zachowuje
ustawienia x87 przy zapisie logu; historyczne master/performance miały starszą
wersję bez jawnego przywracania tego stanu. Wyniki zachowują wspólny protokół,
sejw i przedział tur, lecz nie są identycznym replayem ani izolowanym testem
przyczynowym. Nie przypisujemy całej różnicy wyłącznie czterem zmianom.

| Tura | Master | Performance przed | Performance po | routeRev |
|---|---:|---:|---:|---:|
| 744 | 51.392 | 28.833 | 25.661 | 21.459 |
| 745 | 75.427 | 32.896 | 28.560 | 39.027 |
| 746 | 51.202 | 27.278 | 25.870 | 29.079 |
| 747 | 69.918 | 27.386 | 24.230 | 22.014 |
| 748 | 82.146 | 32.725 | 30.106 | 24.630 |

Testy poprawności: aktywne promocje i BuildUp, 24 000 możliwości jednostki,
1 536 000 punktacji, 12 000 celów oraz 12 000 decyzji konstrukcji; robotnicy
40 000 wyborów, 4080 brzegów obsady i 30 000 relokacji; 3 403 878 granic
matematycznych; obrońcy 24 000 miast i 24 000 fortów, remisy 80/81 tur,
pełne liczenie obsady i naprawy roli, 2 005 002 granice oceny; osiągalność
25 800 przypadków i widoków z rzeczywistymi kontenerami oraz callbackami.
Audyt potwierdził zgodność generic portu, brak zmian pozostałej AI i Assets.
Nie przenoszono LocalEconomy, zmian gospodarki, XML ani dodatkowych warstw.

Nowe trwałe pola/cache: **0 B**. Chwilowe wektory właściwości i kandydatów
oraz bitmapa 3100 B dla tej mapy znikają po decyzji/wyszukiwaniu. Średnia
Private względem dawnego performance: **+2.53 MiB**, szczyt **+8.50 MiB**;
pamięć procesu obejmuje też inne stany AI i fragmentację alokatora.
PythonErr pusty. Instancja testowa zamknięta; pliki moda/INI przywrócone,
oryginalne sejwy i wejściowy Snofru zachowały inwentarze i hashe.
routeRev pozostawiono na d80a7b1d0; niezwiązany brudny skrypt niezmieniony.

Pełne dane: DevExtras/FourOptimizationPortResults_2026-10-16.json.
Surowe przebiegi i snapshot: WorkspaceRoot/Build/FourOptimizationPort_2026-10-16.
Odtwarzanie: RunFourOptimizationPortBenchmark.ps1, ReportFourOptimizationPort.py.
Przygotowanie snapshotu: główny Tools/PrepareDangerBenchmark.py --repository
performance --revision HEAD --light; obserwator w snapshot zachowuje x87.
