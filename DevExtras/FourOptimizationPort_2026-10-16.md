# Port czterech pakietow do performance — 2026-10-16

Baza: `1285cea7e296accc297c8b08f0d64b9067dba5c4`. Cztery osobne commity.
Bez zmian gospodarki, XML, LocalEconomy ani dodatkowych trwalych cache.

1. Properties (`ed6f968a4` z routeRev): aktywne promocje i BuildUp,
   osobna mobilna skutecznosc, miasta z dodatnia potrzeba, zachowanie
   stanowiska przy remisie, ponowne wykorzystanie trasy oraz odroczony flood
   dla budowy przez kontrolery properties. ID i wagi pochodza z XML.
   Weryfikacja natywna: PropertyControlOptimizationRegression.py.

Pomiar zbiorczy calej tury i pamieci po wszystkich czterech pakietach.
