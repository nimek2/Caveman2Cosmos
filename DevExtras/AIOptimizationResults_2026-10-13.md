# Diagnostyka i optymalizacja AI — 13 października 2026

Zakończono trzy osobne optymalizacje i przeniesiono wszystkie do `performance`.
Średni czas tury routeRev spadł z 50,89 do 41,33 s (18,8%). Wynik
`performance` zmienił się z 38,32 do 37,29 s; ten mniejszy efekt wymaga
ostrożności ze względu na zmienność prób. Szczegółowa diagnostyka i lekkie
pomiary czasu są rozdzielone poniżej.

## Oddzielne poprawki

| Poprawka | routeRev | performance | Zakres |
|---|---|---|---|
| Odrzucenie budowy drogi niedostępnej robotnikowi przed kontrolą pola; jedna kontrola gracza zamiast dwóch | a17e310b9 | af28837fe | Bez nowego cache, wymagania budowy zachowane |
| Ograniczenie wyszukiwania trasy według najlepszej osiągalnej punktacji | 08eac6788 | 354dfd27a | Zachowana punktacja, ścisłe `>` i kolejność remisów; performance używa mnożnika 100% |
| Tymczasowa lista ofert mogących odpowiedzieć na istniejące kontrakty | 05b038b65 | 8e0ce9049 | Lista na jedno `makeContract`, bez unieważnień i zapisu do sejwa |

Każda poprawka ma własny commit i może być cofnięta niezależnie.
Diagnostyka jest osobno: 8135a4b7d / c9d277e6c, narzędzia pomiaru
711c139fb / 9a9730e38. XML, gospodarka i wycena budynków nie zostały zmienione.

## Testy poprawności

- VC71, rzeczywisty kod `isRouteValid`: 1152 kombinacje, te same wyniki;
  w części przypadków mniej zapytań gracza.
- VC71, granica punktacji: 842400 granic oraz 20000 sekwencji kandydatów,
  te same zwycięskie oceny i remisy dla zadanych wyników ścieżek.
- VC71, rzeczywisty `findBestUnit`: 144000 porównań, identyczne wybrane
  oferty oraz zapytania o ścieżki; 9216000 -> 2315112 iteracji w fixture.
- Test profilera: zagnieżdżenie, konteksty, granice cache i wyłączenie
  instrumentacji bez wyliczania argumentów.
- Wszystkie trzy testy poprawek uruchomione również w worktree performance.
- Zamrożone wersje przed/po oraz diagnostyczne DLL skompilowane VC71.

Fixture punktacji nie jest dowodem identyczności całej rozgrywki ani natywnego
wyszukiwania A*. Ograniczony zakres wyszukiwania może zmienić wybór ścieżki.
Także końcowe powtórzenia identycznego DLL dają różne odciski stanów od
tury 744; porównanie czasu wymaga powtórzeń, a nie przypisywania każdej
różnicy pojedynczej poprawce.

## Diagnostyka przed/po

Ten sam sejw Snofru-standard4: Atomic, 124x200, 73 miasta, 3863 jednostki.
Każda próba z pełną rekalkulacją i tymi samymi początkowymi ziarnami RNG.
Mediany pełnych logów AI z tur 744-746, po wyłączeniu rozruchu:

| Metryka | performance przed | routeRev przed | routeRev po |
|---|---:|---:|---:|
| UPDATE_MOVES, s | 25.616 | 37.485 | 30.485 |
| Kontrakty: iteracje ofert | 57 098 439 | 135 945 044 | 1 211 673 |
| Kontrakty: selfMs | 1613 | 3040 | 247 |
| Kontrakty: inclusiveMs | 1828 | 10035 | 10412 |
| Wybór tras robotników, inclusiveMs | 7620 | 6993 | 4068 |
| Ścieżki: odwiedzone węzły | 9 903 984 | 19 966 526 | 17 199 113 |
| Ścieżki: inclusiveMs | 10304 | 25258 | 21913 |
| Decyzje jednostek | 5162 | 4933 | 4915 |

Zakresy są zagnieżdżone — nie sumujemy kolumn czasów. Główny narzut moda
w tych próbach to bardziej kosztowne ścieżki/kontrakty, nie sam wzrost liczby
decyzji jednostek. Mniejszy koszt własny kontraktów nie oznacza mniejszego
kosztu ich ścieżek w każdej turze. Szczegółowe liczniki same kosztują, zwłaszcza
przy milionach iteracji; powyższe wyniki służą diagnozie.

Wybrane fazy gospodarki routeRev przed poprawkami, mediany diagnostyczne:

| Faza | ms |
|---|---:|
| LOCAL_PREPARE (obejmuje fazy podrzędne) | 586.115 |
| BUILDING_REQUIREMENTS | 46.526 |
| POPULATION_RESERVE | 0.804 |
| EXPORT_POOL | 5.659 |
| IMPORT_MINIMUM | 3.593 |
| STOCKPILE_FILL | 5.494 |
| TIER_GRAPH | 39.042 |

## Poboczny audyt: góry i oceany

Pathfinding sprawdza cel przez `NewPathDestValid` przed rozwijaniem węzłów,
a przejście przez pola przez `canMoveThrough`/`canMoveInto`. Nie ma potrzeby
powielać tego warunku jako nowego filtra technologii.

- `TECH_MOUNTAINEERING` ma `bCanPassPeaks=1`.
- `PROMOTION_MOUNTAINEER` ma `bCanMovePeaks=1`.
- `PROMOTION_MOUNTAIN_LEADER` dodatkowo ma `bCanLeadThroughPeaks=1`.
- Gotowy Mountaineer: PACK_LLAMA, PACKMULE, WORKMULE, WORKLLAMA,
  INCAN_QUECHUA, TIBETIAN_DOB_DOB, LIGHTNING_WARRIOR, WIRUTI, SSG,
  ZBOJNIK, CAPAYAN_AXEMANS, QHATUQ, TIGURINI_SCOUTS (prefiks `UNIT_`).
  Inne jednostki mogą uzyskać promocję albo uprawnienia ruchu inną drogą.
- Technologie wodne są zależne od jednostki i `TerrainPassableTechs`,
  np. `TECH_SEAFARING` dla Sea, `TECH_ASTRONOMY` dla Ocean w odpowiednich
  wpisach statków. Istnieje wyjątek dla terenów niedostępnych statkom we
  własnych granicach; nie należy odrzucać ich jednym globalnym warunkiem.

Dostępny cel odcięty górami/oceanem nadal wymaga poszukania obejścia.
Cache transportu towarowego nie dowodzi przejezdności dla robotnika: może
zawierać połączenia wodne, a robotnik ma zbudować drogę również tam, gdzie
połączenia towarowego jeszcze nie ma.

Pola nigdy nieodkryte są odrzucane jako węzły pośrednie przez
`pathValidInternal`. `CvReachablePlotSet` również nie rozwija kolejnego
pierścienia przez nieodkryte pole. Nieodkryte pole może być końcem trasy
eksploratora; odkryte pola pod mgłą wojny pozostają dostępne. Walidacja
takiego nieodkrytego celu potrafi odczytać rzeczywisty teren (szczególnie dla
AI); nie jest to jednak szukanie trasy przez całą czarną mapę. Całkowity zakaz
takich celów zmieniałby eksplorację i nie stanowi prostej optymalizacji.

## Końcowe lekkie pomiary

Osiem ukończonych uruchomień: po dwa na każdy wariant, po osiem
przedziałów tury. Odrzucono częściowy przedział 742 oraz pierwszą pełną turę
rozruchową 743. Każdy wariant ma 12 pełnych pomiarów, tury 744–749 w dwóch
ciągłych sekwencjach. Drugą parę uruchamiano w odwrotnej kolejności.

Każde uruchomienie miało potwierdzoną pełną rekalkulację DLL, tę samą kopię
oryginalnego sejwa oraz początkowe ziarna RNG. Kompilacje i testy CPU nie
pracowały równolegle z grą. Ciężkie logi AI były wyłączone, pozostawiono
lekkie pomiary zakresów. Poniższe czasy obejmują więc niewielką instrumentację;
nie jest to pomiar całkowicie bez logów.

| Wariant | Średnia tura, s | Mediana, s | Private, MiB | Working set, MiB |
|---|---:|---:|---:|---:|
| Czysty master cdfe6d817 — pomiar historyczny | 45,25 | 42,50 | 1363,8 | — |
| performance przed | 38,32 | 37,92 | 1378,5 | 1409,4 |
| performance po | 37,29 | 37,47 | 1381,9 | 1412,8 |
| routeRev przed | 50,89 | 50,02 | 1381,8 | 1411,5 |
| routeRev po | 41,33 | 39,78 | 1378,9 | 1408,8 |

Czysty master pochodzi z wcześniej ukończonej próby `master-control-recalc`:
pełna rekalkulacja, identyczny oryginalny sejw, wyłączony rozruch, cztery
pomiary tur 744–747 w jednym uruchomieniu. Pozostałe wiersze obejmują po
12 pomiarów tur 744–749. Nie uruchamiano nowego testu mastera; zestawienie
ma charakter orientacyjny między kampaniami. Nie wyliczamy z tych różnych
zakresów precyzyjnego procentowego zysku względem czystego mastera.
Źródło: `Build/RecalculatedComparison_2026-10-13/FinalResults.json`,
`runs.master-control-recalc`; poprzedni raport
[AIAndPerformance_2026-10-13.md](AIAndPerformance_2026-10-13.md).

Pamięć pozostałych wariantów to mediana median próbek obu uruchomień, nie różnica rozmiaru samych
struktur. Zmiany rzędu kilku MiB nie wskazują na istotny wzrost pamięci.
Najwyższy private bytes routeRev: przed 1404,2 MiB, po 1402,4 MiB. Nie dodano
trwałego cache do miast; lista kontraktów jest chwilowym wektorem indeksów.

- routeRev: **−9,56 s / −18,8%**. Średnie obu prób przed: 50,98 i 50,80 s;
  po: 41,84 i 40,82 s. Poprawa wystąpiła w obu powtórzeniach.
- performance: **−1,03 s / −2,7%**. Średnie przed: 37,57 i 39,07 s;
  po: 37,37 i 37,21 s. Różnica między próbami przed jest większa niż
  średni zysk; nie traktujemy go jako mocnego dowodu przyspieszenia całej tury.
- Narzut moda nad performance: przed **32,8%**, po **10,8%** względem
  również zoptymalizowanego performance. Względem niezmienionego performance
  nowy mod ma **7,9%** narzutu.
- To porównanie z branchem performance, czyli masterem z wcześniejszymi
  optymalizacjami. Historyczny pomiar czystego mastera jest dodatkowym punktem odniesienia.

### Tura po turze

Średnie z dwóch powtórzeń, sekundy; kolumna czystego mastera to jeden
wcześniejszy przebieg. Nie rozgrywano pełnych 30 tur:
porównanie obejmuje ciągłe sekwencje i sześć pełnych tur po rozruchu.

| Tura | Czysty master, historyczny | performance przed | performance po | routeRev przed | routeRev po |
|---|---:|---:|---:|---:|---:|
| 744 | 43,50 | 34,97 | 35,03 | 61,80 | 57,30 |
| 745 | 41,50 | 35,85 | 35,82 | 43,26 | 39,78 |
| 746 | 38,39 | 31,30 | 33,64 | 55,83 | 44,64 |
| 747 | 57,59 | 40,50 | 40,27 | 52,20 | 34,83 |
| 748 | — | 42,59 | 39,26 | 46,51 | 32,86 |
| 749 | — | 44,72 | 39,72 | 45,75 | 38,60 |

Pierwsza para lekkich prób routeRev miała identyczne odciski stanu gry i
lokalnej gospodarki dla wszystkich porównywanych tur. Druga para różniła się
od tury 745, a gospodarka od 746. Także powtórzenia tego samego DLL nie były
identyczne. Wyniki nie dowodzą zachowania każdej decyzji AI; na czas wpływają
również różne późniejsze stany rozgrywki. Testy jednostkowe potwierdzają
zachowanie opisanych lokalnych reguł, nie pełną deterministyczność gry.

### Co pozostaje kosztowne

| Zakres routeRev po, mediana median | Sekundy |
|---|---:|
| UPDATE_MOVES | 32,529 |
| ECONOMY_BATCH | 0,753 |
| BONUS_EFFECTS | 0,533 |
| TRADE_ROUTES | 0,067 |
| POPULATION_EFFECTS | 0,003 |

Zakresy mogą być zagnieżdżone i nie należy ich sumować. Największy kandydat
pozostaje w decyzjach/ruchu AI i zapytaniach o ścieżki. Sama gospodarka,
rezerwa populacji, stockpile i graf tierów nie wyjaśniają większości narzutu.
Nie dodano oszustw AI ani kolejnych zmian wyceny gospodarki: obecne pomiary
uzasadniały najpierw usunięcie zbędnego wyszukiwania.

Kolejne propozycje, **niewdrożone**:

1. Zmierzyć powtarzanie identycznych zapytań o osiągalność w jednym
   dopasowaniu kontraktów; dopiero wtedy rozważyć krótkotrwałe współdzielenie
   wyniku z pełnym kluczem parametrów ruchu.
2. Zbadać bezpieczny filtr dostępnych obszarów ruchu jednostki po znanym
   terenie. Sieć transportu towarów nie może zastąpić tego filtra.

### Czy robotnicy pracują więcej?

Mediany szczegółowej diagnostyki 744–746:

| Robotnicy | performance przed | routeRev przed | routeRev po |
|---|---:|---:|---:|
| Decyzje jednostek UNITAI_WORKER | 288 | 287 | 308 |
| Zapytania o ścieżki | 25 547 | 33 176 | 26 844 |
| Czas ścieżek, ms | 3911 | 5295 | 3233 |

Nowe zasady już zachęcają do pracy nad dostawami i ulepszaniem przepustowości.
Jednak większa liczba zapytań o ścieżki nie jest liczbą ukończonych ulepszeń.
Przed poprawkami mod miał podobną liczbę decyzji robotników, ale około 30%
więcej zapytań o ścieżki. Po poprawkach więcej decyzji mieści się w mniejszym
koszcie wyszukiwania. Nie mierzono liczby wszystkich ukończonych budów,
więc obserwacja większej aktywności na mapie pozostaje wskazówką gameplayową.

### Artefakty i kontrola zakończenia

- `Tools/CompareAIContextCampaign.py`: weryfikuje rekalkulację, ciągłość tur,
  brak błędów Python, zgodność DLL/sejwa i przywrócenie instalacji.
- `Build/AIContextCampaign_2026-10-13/LightResultsFinal.json`: pełne wyniki,
  manifesty, czasy poszczególnych prób i odciski stanów.
- `Build/AIContextCampaign_2026-10-13/AggregatesFinal.json`: zestawienie.
- `Build/RecalculatedComparison_2026-10-13/ai-context-*-light*/Baseline`:
  surowe logi, próbki pamięci i kopie sejwów. Artefakty Build są lokalne,
  wyłączone z Git.

Wszystkie osiem lekkich prób przeszło kontrolę: brak wpisów PythonErr,
rekalkulacja zakończona, instalacja wraz z pierwotnym DLL przywrócona,
oryginalny sejw niezmieniony. Nie przygotowano ZIP-a ani nie podmieniono
na stałe DLL użytkownika.
