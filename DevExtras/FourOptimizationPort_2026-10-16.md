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
