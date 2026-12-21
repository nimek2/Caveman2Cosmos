# Caveman2Cosmos — kontekst optymalizacji tur AI

**Fork** [nimek2/Caveman2Cosmos](https://github.com/nimek2/Caveman2Cosmos) · **Gałąź** `codex/phased-turns-sunlight` · **Ostatni opisany kod** [dd915409d](https://github.com/nimek2/Caveman2Cosmos/commit/dd915409dcb76d94f196ad241f3e79923329181a)

**Cel gracza** to jak najkrótsze oczekiwanie od końca własnej tury do odzyskania sterowania przy AI, która pozostaje groźnym przeciwnikiem. Docelowy scenariusz to wszystkie dziesięć opcji włączonych razem. Oddzielne przełączniki ułatwiają profilowanie, porównania i izolowanie regresji.

**Stan prac** — po scaleniu `7c64ee7d8` z [masterem C2C](https://github.com/caveman2cosmos/Caveman2Cosmos/commit/f2dc2fb7c20e326e0378c70416bc1a97dbbb56f1) dodaliśmy [Fluid End Turn](FluidEndTurn.md) w `391557470`. Opcja 10 udostępnia planowanie po ruchach AI. Jeden wątek x86 rozlicza świat i aktywację, w tym fazy opcji 2. Sterowanie w podglądzie jest ograniczone. [PF1–PF5](#integracja-pf1pf5-na-x86) rozwijają istniejące opcje i zachowują ten podział pracy. Dodaliśmy [format V5 i zapis automatyczny w tle](#zapis-v5-i-autozapis-x86). [Dynamic Viewport](#dynamic-viewport-x86) ma własne ustawienia grafiki BUG. Wdrożyliśmy [poprawkę dowódców, PF6 i PF7](#dowódcy-pf6-i-pf7-na-x86). [Diagnostic Saves DS1–DS7](DiagnosticSaves.md) zbiera lokalne raporty x86 wyłącznie dla V5. [PF8 i PF9](#pf8-i-pf9-na-x86) ograniczają pracę przy usuwaniu jednostek i resetowaniu kolejki pathfindera. Po scaleniu mastera `b4751cee9` dodaliśmy [PF10–PF13](#pf10pf13-na-x86) dla tras, promocji i spawnów. [Etap A i PF14–PF17](#etap-a-i-pf14pf17-na-x86) poprawiają obsługę statusów i rozkazów oraz ograniczają zbędne przerzuty garnizonów i specjalistów. [Etap B i PF18–PF25](#etap-b-i-pf18pf25-na-x86) zabezpieczają trasy i rozkazy, zmieniają obsługę garnizonów i transportów oraz ograniczają powtarzanie ocen bojowych. Nadal brakuje pomiaru na Sunlight i sprawdzenia zachowania EXE w grze. Równoległe planowanie decyzji AI pozostaje odrębną propozycją.

[Opcje](#dziesięć-opcji-i-ich-zależności) · [Kolejność tury](#rzeczywista-kolejność-tury-z-opcją-2) · [Cache i indeksy](#co-wolno-współdzielić) · [Historia](#historia-zmian-ważnych-dla-regresji) · [Wyniki](#jak-czytać-wyniki) · [Testy](#polecenia-do-odtworzenia) · [PerformanceFinal z forum](#performancefinal-z-forum) · [Dalsze prace](#co-warto-zrobić-dalej)

## Jak wznowić pracę

1. Sprawdź fork, gałąź, stan katalogu roboczego i nowsze commity. Jeśli historia jest płytka, przed testami sprawdź dostępność rewizji odniesienia. Nowszy kod może zmieniać ustalenia tego dokumentu.
2. Przeczytaj [opis opcji](PerformanceOptions.md), a następnie dokumentację mechanizmów związanych z aktualnym zadaniem. W starszych rozmowach i testach występuje inna numeracja.
3. Ustal, czy bieżące polecenie dotyczy analizy, czy wdrożenia. Poniższe pomysły są materiałem do decyzji. Sama lektura dokumentu nie oznacza zlecenia zmian.

```sh
git remote -v
git status -sb
git log -8 --oneline
git log --oneline 9b16962d7..HEAD -- Sources Assets Test Docs
```

### Ustalenia współpracy

- Rozmawiamy po polsku. Oceniaj zysk w skali całej tury, także na dużych mapach. Właściciel nie chce setek linii kodu ani wielomegabajtowych cache’y dla marginalnego zysku. Przykład z rozmowy to 100 ms przy koszcie 1000 linii i 10 MB. Oceniaj te proporcje indywidualnie.
- Rozszerzaj istniejące opcje. Zachowuj możliwość wyłączenia mechanizmów do diagnostyki. Nie zmieniaj domyślnych ustawień bez ustalenia tego z właścicielem.
- Przy wdrożeniu odtwórz błąd, zapisz poprawkę w oddzielnym commicie, a optymalizację porównaj z poprawioną bazą. Testuj przed i po, osobno sprawdzaj poprawność, koszty oraz współdziałanie opcji. Odnotuj celowe zmiany decyzji AI.
- Właściciel chce wysyłać ukończone zmiany na powyższą gałąź swojego forka. Sprawdź adres `origin`, wypchnij zwykłym pushem i potwierdź zgodność zdalnego SHA z lokalnym. Po większym wdrożeniu uzupełnij ten dokument o rewizję kodu, wyniki i otwarte pytania.

## Dziesięć opcji i ich zależności

W grze otwórz **BUG → General → Misc → Enable All Performance Optimizations**. Przycisk zapisuje komplet ustawień. **Minimize AI Turn Slices**, profilowanie i logowanie pozostają osobne. Wszystkie 10 opcji (14 kluczy) jest domyślnie włączonych. BUG zachowuje wartości jawnie zapisane w INI. Przycisk nie zmienia ustawień autozapisu. Stary profil może zawierać częściowo włączoną grupę, nawet gdy jej pole w interfejsie jest odznaczone.

| Nr w BUG | Mechanizm | Stare ID | Co robi i z czym współpracuje |
|---|---|---|---|
| 1 | [Limit Scene Redraw](LimitSceneRedraw.md) | 1 | Ogranicza pracę kamery, widoku i wczytywanie grafiki podczas oczekiwania. EXE nadal obsługuje okno, prezentację i animacje. |
| 2 | [Smart Turn Processing](PhasedTurns.md) | 2 | Grupuje gospodarkę, politykę, dyplomację i finalizację. Łączy odroczone aktualizacje partnerów handlowych. Współpracuje z 9 przy zdarzeniach. |
| 3 | [Persistent AI Plans](PersistentAIPlans.md) | 3 | Dowódca grupy pamięta jeden cel przez maksymalnie 3 lub 5 tur zależnie od roli. Ponownie sprawdza bezpieczeństwo, cel i postęp. Współpracuje z 7 i 8 przy marszu, pracy i odwrocie. |
| 4 | Adaptive AI Management — [miasta](AdaptiveCityManagement.md) i [imperium](AdaptiveEmpireManagement.md) | 4, 5 | Niezależne terminy przeglądów obywateli, produkcji, potrzeb robotników, strategii i finansów. Stabilność wydłuża odstępy, zdarzenia mogą przyspieszyć przegląd. Dzieli indeksy wycen z 5 i 6. |
| 5 | [Smart Unit Processing](SmartUnitProcessing.md) | 6 | Kolejka ruchów, wznowienia, timery, utracone grupy, misje, promocje, ulepszenia i limity powtarzanych wyszukiwań. Razem z 6 i 8 współdzieli zasięg. |
| 6 | [Smart Map Processing](SmartMapProcessing.md) i [Smart Plot Processing](SmartPlotProcessing.md) | 7, 12 | Indeksy własności, widoczności, jednostek i złóż, regionalne wersje zagrożeń, maska aktywnych pól, propagacja właściwości. Dostarcza kandydatów m.in. dla 5, 7 i 8. |
| 7 | [Smart Task Management](SmartAI.md) | 8, 10, 11 | Łączy [robotników](SmartWorkerManagement.md), garnizony i transport. Wszystkie trzy części razem aktywują też Property Control, leczenie i dodatkowe przydziały. |
| 8 | [Smart Pathfinding](SmartAI.md#8-smart-pathfinding) | 9 | Spójność lądu i wody, dostęp polityczny, wyszukiwania pomocnicze w DLL, StepFinder, ponowne użycie tras. Interfejs gracza zachowuje swoją obsługę. |
| 9 | [Smart Python Processing](SmartPythonProcessing.md) | 13 | Ogranicza wywołania Pythona, pamięta ustawienia i wykorzystuje [standardowe reguły w DLL](TurnRules.md), m.in. dla Tech Diffusion. Niestandardowe procedury mogą wymagać powrotu do Pythona. |
| 10 | [Fluid End Turn](FluidEndTurn.md) | 14 | Kończy okres ograniczania odświeżania z opcji 1 i uruchamia rozliczenie świata na jednym wątku x86. Obsługuje opcję 2 włączoną i wyłączoną. |

Źródłem mapowania są `KEYS` i `GROUPS` w [PerformanceOptions.py](../Assets/Python/BUG/PerformanceOptions.py). Do 13 dotychczasowych kluczy w `BUG Main Interface.ini` doszedł `FluidEndTurn`. Pełna maska panelu ma wartość 16383, a macierzy symulacji 8191. Funkcja `performancePlayerMask` przekazuje tylko stare ID 3–12. Pozostałe ustawienia są odczytywane oddzielnie.

[PerformanceOptions.inl](../Sources/PerformanceOptions.inl) zawiera `beginWorld`, `beginPlayers` i `resetMap`. Ustawienia tury wchodzą w życie na granicy rundy. Typowy zakres to zwykła gra jednoosobowa na Ziemi. Sprawdź [warunki aktywacji](../Sources/PerformanceOptions.h) i wykluczenia konkretnej funkcji, zwłaszcza dla gracza, automatyzacji, NPC, innych map, trybów symultanicznych, World Buildera i Advanced Start. Do gry potrzebna jest zgodna para przebudowanej DLL Windows i plików Assets z tej samej rewizji.

## Dowódcy, PF6 i PF7 na x86

Punktem wyjścia jest `660758f5f`. Ustawienia domyślne, format zapisu oraz liczba przełączników BUG pozostają bez zmian. Do nowej DLL trzeba dołączyć [CvMainInterface.py](../Assets/Python/Screens/CvMainInterface.py).

- **Dowódcy** [ab710eee9](https://github.com/nimek2/Caveman2Cosmos/commit/ab710eee90fa4543e8645a37685d1e49ca1b6f17). Niezależnie od optymalizacji odczyt dodatniego trafienia weryfikuje ID w rejestrze właściciela, tożsamość, gotowość i opóźnioną śmierć. Po utracie roli lub punktów dowodzenia można wybrać następcę. Podgląd walki nie zapisuje nowego przydziału. Zmiana wyboru po utracie ważności poprzedniego dowódcy jest zamierzona.
- **PF6** [f842501bb](https://github.com/nimek2/Caveman2Cosmos/commit/f842501bb37fac61689c20bec46d51d903819e81). Opcja 9 wykorzystuje dane o dyplomacji podczas samego migania wierszy. Pełne odświeżenie tabeli czyści historię. Zmiana tury, obserwatora, drużyny lub zestawu widocznych informacji wymaga nowego odczytu. DLL sprawdza odmowę udziału w wojnie (WHEOOH) w jednym wywołaniu z Pythona. Zwykła podpowiedź kontaktu jest ważna w obrębie tego samego wycinka tury, dla tego samego gracza i obserwatora. Klawisze modyfikujące omijają cache.
- **PF6 i Fluid**. Opcja 10 niezależnie od 9 zachowuje ostatnią narysowaną tabelę podczas pracy i publikacji workera. Odświeżenie czeka na pierwszą bezpieczną klatkę. Dostępna jest tylko ostatnia zwykła podpowiedź dla pasującego gracza. Przy braku danych podpowiedź pozostaje pusta. Dane prezentacji nie zasilają decyzji AI.
- **PF7** [737d3c0dc](https://github.com/nimek2/Caveman2Cosmos/commit/737d3c0dc267a95ca6cdd8b78fb7969109578472). Opcja 5 wykorzystuje [profile klas](../Sources/CombatProfileCache.h) w obu kierunkach porównania siły jednostek. Pełna uporządkowana lista klas rozstrzyga zgodność. Zastąpienie jednego z 4096 profili nadaje mu nową wersję i unieważnia powiązane sumy oraz maski. Cztery wpisy na jednostkę przechowują sumy własne. Bieżący dowódca wnosi wyłącznie jego dodatkowe modyfikatory, a efekty stosu są oceniane na bieżąco. Zmiany przynależności do klas i modyfikatorów, w tym z promocji, unieważniają dane także po wyłączeniu opcji. Reset, przypisanie i wczytanie odrzucają dane pochodne. Podgląd walki, aktywne rozliczenie Fluid, odczyt zapisu i jednostki z zerową bazową siłą walki korzystają z pełnego obliczenia.
- **Pamięć PF7**. Układ Clang 23 Windows x86 daje 1516 → 1524 B dla `CvUnit`, 80 B dla przydzielanego na żądanie cache oraz 4096 × 48 B = 192 KiB dla rejestru, dodatkowo bufory list klas, masek i narzut alokatora. Test i386 z GCC ma inne wyrównanie. Rejestr zawiera tylko numery klas i maski, bez wskaźników do jednostek.

### Kontrola przed i po

| Próba | Baza | Po wdrożeniu |
|---|---|---|
| [Dowódcy](../Test/CommandLeaders/test.py), celowo dobrane przypadki lądowe i morskie | 36 błędnych odczytów na 60 | 0 na 60, w tym odczyty podglądu i ponowny wybór |
| [PF6](../Test/ScoreboardDisplay/test.py), 41 graczy × 120 odświeżeń, pełna zmiana co 10 klatek | 4920 odczytów wierszy dyplomacji | 492, te same cztery pola w każdym wierszu. Zgodne filtry dla 74 088 trójek drużyn. Sprawdzono 4 kombinacje 9 i 10 oraz 30 klatek oczekiwania |
| [PF7](../Test/CombatProfile/test.py), 150 tys. zestawień i 150 tys. sprawdzeń przynależności | Suma kontrolna 577631263 | Taka sama, każdy wynik porównany z pełnym skanem. Sprawdzono także zmianę dowódcy, stosu, wymianę profilu po kolizji i zmianę przy wyłączonej opcji |
| PF7, 120 tys. porównań z 30 jednostkami o identycznych 32 klasach | 3 840 000 odczytów bazowego modyfikatora | 32 odczyty. Suma w obu wariantach 5 760 000 |

To korzystne obciążenia syntetyczne. Liczby odczytów nie określają przyspieszenia pełnej tury. Początkowy rejestr przestawał przyjmować nowe zestawy po 4096 profilach. Test dużej liczby zmian wykrył utratę korzyści, stąd wersjonowane zastępowanie wpisów.

Przed i po porównano wyniki SmartUnitProcessing, SmartPythonProcessing, FluidEndTurn i PerformanceFinal. Po wdrożeniu przeszły 32 zestawy `Test/*/test.py`. Nowe fragmenty C++ uruchomiono jako i386 pod QEMU, także z kontrolą niezdefiniowanego zachowania w trybie przerwania wykonania i asercjami libstdc++. Test HUD używa fragmentów rzeczywistego Pythona z podstawionym interfejsem.

Kontrola BUG objęła 1024 ustawienia i 16 384 profile kluczy. PerformanceIntegration przeszedł 384 przypadki podstawowe i 51 rozszerzonych, oba pliki CSV są bajtowo zgodne z wcześniejszą bazą sprzed Dynamic Viewport. Osobny test Fluid objął 120 rund.

Kontrolna kompilacja krzyżowa objęła wszystkie 170 plików C++ DLL dla Windows x86, Clang i LLD 23.1.8, SSE2, /O2, Full LTO i wcześniejsze obiekty Xerces. Zweryfikowano PE32 i386, Large Address Aware, zasoby i zgodność 1315 nazw oraz numerów eksportów z poprzednią testową DLL Clang 23. Biblioteki nie uruchamiano w Civ4.

W grze pozostaje sprawdzić Sunlight na tej samej kopii zapisu. Dla PF6 porównać zmianę dyplomacji w turze, miganie, Ctrl, pierwsze najechanie na gracza w Fluid bez zapamiętanej podpowiedzi oraz pierwszą klatkę po publikacji. Dla PF7 z tego samego stanu porównać opcję 5 wyłączoną i włączoną przy pozostałych aktywnych, zwłaszcza po awansie, utracie dowódcy i wczytaniu V4/V5. Zmierzyć całą turę, pamięć procesu, zgodność rozkazów i stan RNG.

## Dynamic Viewport x86

Port z forumowego PerformanceFinal w `59689924f`. Poprawki obejmują zwalnianie grafiki (`24603a0cb`), rysowanie (`cdd3f95cd`), trasę (`9beaf34f1`) i W (`52e77ecca`). Źródła PF posłużyły za bazę kodu DLL i testów. Obsługę kamery w Pythonie odtworzono według wywołań DLL i przypadków testowych PF. Część nakładek wymagała dodatkowych zmian względem PF.

- **BUG → General → View options**. Domyślnie włączone, 40 × 26 pól, wyprzedzenie po 4 pola na każdej osi. Pięć ustawień jest odczytywanych raz po inicjalizacji BUG. Zmiana wymaga restartu gry. Stare klucze statycznego widoku zastąpiły [nowe klucze](PerformanceOptions.md#dynamic-viewport). Przycisk dziesięciu optymalizacji nie zmienia widoku.
- **W** wybiera gotowe grupy najpierw w widoku. Od `bffc8decc` po wyborze grupy W wymusza ponowne wycentrowanie, gdy do którejkolwiek krawędzi widoku pozostają 0, 1 lub 2 pola i przesunięcie może zwiększyć odstęp od HUD. Trzy pola wystarczają. Odległość liczymy względem początku okna na mapie świata z uwzględnieniem zawijania. Przy nieprzekraczalnej granicy świata unikamy przeładowania, które nie poprawiłoby położenia jednostki. Kolejka prezentacji jest odrębna od rozkazów, ruchu i automatycznego wyboru. Podczas przełączenia kolejne W nie dodaje drugiego przeskoku.
- **Współrzędne**. Reguły, odległość, widoczność, cel rozkazu i położenia zapisywane w Pythonie używają mapy świata. Każde pole rysunku przechodzi osobno przez `isDrawableInViewport()` i odwzorowanie na bieżące pole renderera. Na biegunach część fizycznie obecnych pól jest zamaskowana. Centrum zasięgu może leżeć poza widokiem. Dotmapa i edytor sprawdzają również zmianę maski. Minimapę całego świata i odtwarzanie historii nadal rysujemy we własnych układach współrzędnych.
- **Trasa**. `setupInterfacePathFinder` inicjalizuje siatkę podglądu według wymiarów widoku. Po przesunięciu trzeba odrzucić zapamiętane węzły, po skoku odtworzyć siatkę i po zakończeniu przełączenia odświeżyć podgląd także przy nieruchomym kursorze. Sąsiedztwo pól sprawdzamy na prawdziwej mapie. Osobne rozszerzenie trasy ze źródłem poza widokiem, obsługa natywnych wskaźników i ograniczenia kamery zależą od `ENABLE_NATIVE_EXE_PATCHES` i zgodności EXE. W repozytorium ten przełącznik pozostaje wyłączony.
- **Integracja**. Podczas pracy Fluid i ograniczania odrysowania zatrzymujemy przesuwanie widoku w wywołaniu klatkowym. Zachowujemy zwalnianie pamięci pod presją i bariery `WorldPlotRefresh::beforeSymbolRead()`, również przed ukrywaniem grafiki i odświeżeniem rzek. Przy zwalnianiu starego widoku nie wolno ponownie tworzyć modelu pola, także przy wyłączonym stronicowaniu.

Testy `python3 -B Test/DynamicViewport/test.py` w `b070f0bdf` obejmują przesunięcia w obu osiach, skoki, krawędzie, maski, częściowe zasięgi, dotmapę, znaki, wybór grup, stronicowanie i podgląd trasy. Przed zmianą 7 z 28 wywołań rysowania w dwóch metodach `CvGameInterface` dostawało wprost współrzędne świata. Po zmianie wszystkie 28 przechodzą przez wspólne funkcje rysujące. Próba kontrolna z dawnymi wymiarami siatki odtwarza błąd przejścia między kolumnami 39 i 0. Test używa zastępczego wyszukiwania i właściwych procedur DLL. Nie mierzy czasu tury ani liczby klatek w grze.

Przed integracją przeszło 28 zestawów, po niej 29. Zestaw Dynamic Viewport przeszedł także z kompilacją testów C++ dla i386 oraz osobno z ASan i UBSan. Trzy pliki wyników integracji (`base`, `all`, `groups`) były identyczne bajtowo z bazą `3761ef2c2`. Końcowa biblioteka Clang 23 LTO dla Windows x86 przeszła kontrolę PE32, LAA, zasobów i 1315 eksportów z zachowaniem nazw oraz numerów porządkowych. Testy Pythona korzystały z atrap interfejsu gry.

Do sprawdzenia w BtS na Sunlight pozostają obraz i stabilność po wczytaniu, W przy obu biegunach, dotmapa z aktywną edycją, zakresy dowódców i ostrzału przecinające krawędź, stacjonarny kursor podczas skoku minimapą oraz powrót do wyboru po Fluid. Powtórzyć przy obu ustawieniach stronicowania. Szczegóły zawiera [lista kontroli](PerformanceOptions.md#dynamic-viewport).

## Etap B i PF18–PF25 na x86

Bazą jest `f5c598dde` po PF17. Porównanie z forum dotyczy źródeł Developers Core w `b957f3c5e`. Zostają dotychczasowe przełączniki BUG, format zapisu oraz jeden worker x86. Nie zmienialiśmy Assets. Część zmian wpływa na decyzje AI, więc kolejne tury dwóch wersji mogą się różnić nawet przy tym samym zapisie początkowym.

### Zabezpieczenia niezależne od BUG

| Zmiana | Zakres |
|---|---|
| B1 `f50fa2200` | Przy zwalnianiu mapy i powrocie na mapę porzuć wynik i kolejkę A* przed resetem puli. Unieważnij koszty i zasięg. Przesunięcie viewportu nie przełącza mapy. |
| B2 `b0d5ddace`, `dd915409d` | Tylko główny generator mapy korzysta z pól w `CvPlot`. Przy wyczerpaniu numeracji zeruje ważność wpisów. Generatory tymczasowe mają prywatne drzewa `std::map` o rozmiarze zależnym od liczby odwiedzonych pól. Odczyt przy trafieniu w głównym generatorze pomija obsługę alokacji i prywatnych wpisów. |
| B3 `b38901092` | Po synchronicznym rozkazie wejścia na pokład odszukaj pasażera i pozostałą grupę po ID przed ponownym połączeniem. |
| B4 `78a8a83d4` | Po szturmie ponownie sprawdź napastnika, zajęcie miasta i obecność na polu. Po rozkazie postoju sprawdź ponownie obrońcę. |
| B5 `ddd5dc6e6`, B6 `96312c1e8` | Uwzględnij brak najlepszego obrońcy przy łączeniu grup i ruchu do jednostki. Odrzuć nieistniejących, martwych lub oczekujących na usunięcie kandydatów. |
| B7 `7529aade9` | Odrzuć brakujące pola oraz adresy spoza tablicy pól właściwej mapy przed diagnostyką i tworzeniem jednostki tymczasowej. Test adresu nie wykryje ponownego użycia tego samego miejsca w pamięci. |
| B8 `9b6551f8f` | Zachowaj `MOVE_WITH_CAUTION` przy wykonywaniu ruchu medyków i specjalistów od właściwości również w starszej ścieżce AI. Pomijaj brak kroku oraz ruch w miejscu. |
| Dodatkowe `202bb3707`, `827f630e5` | Po wykonaniu decyzji jednostki i po rozkazie lidera sprawdź, czy gracz nadal ma tę jednostkę lub grupę, zanim wykona się dalsza obsługa. |

### Zmiany decyzji i ograniczanie obliczeń

- **PF18** (`b8e53ac8c`, opcja 7). Przy strategicznej ocenie miasta zwykłej AI dolna granica lokalnego wkładu zagrożenia wynosi zero. Duża własna załoga nie odejmuje wartości wynikającej z innych przesłanek. Taktyczne zapytania nadal zwracają liczby ze znakiem.
- **PF19** (`57d771413`, korekta kompilacji `136d36c61`, opcje 3 i 7 razem). Wznawiamy marsz na posterunek zapisany w misji miasta lub fortu. Ponownie sprawdzamy stan oddziału i celu, bezpieczeństwo, możliwość opuszczenia miasta, zapotrzebowanie, inne posiłki i trasę z limitami PF14. Bez potwierdzenia uruchamiamy zwykłe planowanie. Grupy szukające partnera nie wybierają takiego garnizonu w drodze.
- **PF20** (`acbc7f063`, opcja 8 i `e5bd2b88f`, opcja 7). Sonda trasy przy grupowaniu respektuje limit wywołującego również poza indeksem zadań. Dla bezczynnego generała, obrońcy miasta lub eskorty morskiej dotychczasowy brak limitu zastępujemy sześcioma turami. Każdy jawny limit ma pierwszeństwo. Na rozległej mapie odległy partner może przez to pozostać sam.
- **PF21** (opcja 7). Broker pomija ładunek i jednostki z rozkazem wejścia na istniejący własny statek (`99bd5dce8`). Po ruchu pasażer może od razu wejść na pokład w porcie (`0a0e527c3`). Po częściowym marszu może odzyskać rezerwację statku, jeśli kolejka jest pusta (`451a0f0f4`). Prom robotników wyładowuje po ID tylko potrzebnych i uprawnionych robotników (`7b3738466`). Reszta ładunku zostaje na statku.
- **PF22** (`6569668ab`, opcja 5). Przy wyborze statusu wynik oceny zagrożenia dla modyfikatorów bojowych obowiązuje przez jedno wywołanie.
- **PF23** (`efb6e0188`, opcja 5). Pytanie, czy wskazana jednostka jest najlepszym obrońcą właściciela, kończy się przy pierwszym lepszym kandydacie. Obowiązuje oryginalny porządek remisów. Podgląd walki używa pełnej funkcji.
- **PF24** (`c89f70366`, opcja 4). Trafienie w cache produkcji jednostki niewymagającej żywności pozwala pominąć skan wzrostu po potwierdzeniu kryteriów i `canTrain`. W tej próbie efekt był mały.
- **PF25** (`2792a5c31`, opcja 5). W sześciu funkcjach wyboru celów ataku i bombardowania pierwsze pytanie o przechwycenie korzysta z oryginału. Kolejne mogą korzystać z lokalnej listy kandydatów obejmującej obszar decyzji. Zasięg sprawdzamy dla każdego celu, zachowując kolejność graczy i jednostek. Zmiana `UnitWork::reachRevision()` wymusza odbudowę. Lista wygasa wraz z decyzją.

### Testy etapu B i PF18–PF25

[PathOwnership](../Test/PathOwnership/test.py) sprawdza przeplatanie dwóch generatorów i mierzy odczyty głównego generatora. Na 65 536 polach wykonaliśmy 1500 resetów po 2048 odczytów, z 256 różnymi polami w serii. Wszystkie warianty dały sumę 13 824 000. W PF17 drugi generator nadpisał wpis pierwszego. Forum i nowy wariant zachowały niezależność. Wstępny wariant B2 w Clang 23 miał medianę 86,4 ms wobec 29,0 ms w PF17. Po oddzieleniu obsługi nietrafień ostatnia seria 18 naprzemiennych uruchomień na wariant dała **26,1 ms** wobec 29,5 ms w PF17 i 40,9 ms dla tablicy 4096 kubełków z forum. To czas CPU fragmentu C++ pod QEMU i386 z Clang 23 i libstdc++. Pomiar nie obejmuje pracy prywatnego drzewa w dużej trasie, pełnego A* ani DLL gry.

[DecisionChecks](../Test/DecisionChecks/test.py) i [Staging](../Test/Staging/test.py) używają wybranych funkcji lub ich fragmentów z atrapami stanu gry. Pierwsza część poniższej tabeli porównuje przypadki względem PF17, druga wyłączenie i włączenie optymalizacji w tej samej rewizji.

| Próba | Przed | Po |
|---|---:|---:|
| B3/B4, odwołania do usuniętych obiektów w symulacji rozkazu | 2 | 0 |
| PF18, rozbieżności z nową regułą presji | 100/404 | 0/404 |
| PF20, rozbieżności z nowym limitem | 3/112 | 0/112 |
| PF21, utrzymana rezerwacja / załadunek po dojściu | 0 / 0 | 1 / 1 |
| PF21, wyładowani przy zapotrzebowaniu na jednego robotnika | 3 | 1 |
| PF22, pytania o zagrożenie | 192 | 6 |
| PF23, wywołania punktacji obrońcy w 16 384 sprawdzeniach na wariant | 1 048 576 | 106 127 |
| PF24, skany pól miasta w 64 konfiguracjach | 32 | 30 |
| PF25, kontrole kwalifikacji przechwytujących | 4265 | 88 |

PF19 wznowił dwa poprawne rozkazy, w dziesięciu przypadkach oddał decyzję zwykłemu planowaniu. PF22–PF25 zachowały sprawdzane wyniki, w tym wybór przechwytującego dla 289 celów i ponowne sprawdzenie po zmianie rewizji. Liczniki nie określają częstości zdarzeń na Sunlight ani skrócenia czasu całej tury.

Przeszło 37 zestawów `Test/*/test.py`. Dla 13 zestawów uruchomionych przed zmianami i po nich wcześniejsze wyniki były zgodne po odfiltrowaniu czasu, danych ELF oraz dodanej linii PF18. Cztery zestawy (PathOwnership, DecisionChecks, CitySupport, Staging) przeszły też osobno w Clang 23 oraz w GCC z pułapkami UBSan i kontrolami libstdc++. Panel BUG przeszedł 1024 ustawienia i 16 384 profile. Macierze 384 i 51 scenariuszy integracyjnych były identyczne bajt w bajt z PF17. Po wydzieleniu obsługi nietrafień powtórzyliśmy oba zestawy czytające CvPathGenerator.cpp.

Clang 23 Full LTO, x86, 170 plików obiektowych z Sources. DLL ma format PE32 i386 z LAA i zasobami, te same 1315 nazw i numerów eksportów co PF17. Identyfikator PDB `5C687F82-4497-326C-4C4C-44205044422E`, wiek 1, zgadza się z DLL. Linker zgłosił te same 79 ostrzeżeń dotyczących danych debugowania starszych bibliotek co w PF17.

W grze trzeba sprawdzić przede wszystkim powroty między mapami, wczytanie innego zapisu, śmierć lidera podczas rozkazu, odbicie miasta, odejście posiłków z zagrożonego miasta, dostępność eskort daleko od portów, mieszany ładunek i przechwytywanie przy krawędzi zawijanej mapy. Pozostaje pomiar pełnej tury na Sunlight i ocena skuteczności AI.

## Etap A i PF14–PF17 na x86

Punkt odniesienia to `038be30f7` po PF13. Etap A działa niezależnie od BUG. PF14–PF17 rozwijają [Smart Task Management](SmartAI.md#garrison-assignments-in-smart-task-management), opcję 7. Nie zmienialiśmy formatu zapisu, liczby opcji ani podziału pracy między grę a worker x86.

### Poprawki niezależne od ustawień

Każda poprawka ma osobny commit. Liczby pochodzą z celowo skonstruowanych przypadków brzegowych w [CitySupport](../Test/CitySupport/test.py). Częstości z tej tabeli nie opisują częstości błędów w grze.

| Zmiana | Sprawdzany przypadek | Przed | Po |
|---|---|---:|---:|
| A1 `46f35b367` | Za mały bufor modyfikatorów szybkości budowy przy różnych rozmiarach tabel | 10/25 | 0/25 |
| A2 `586c75f31` | Dostępy do nieaktualnych obiektów po synchronicznej misji obrońcy | 4 | 0 |
| A3 `422f5c6c8` | Błędna liczba odchodzących obrońców dających zadowolenie w centrum miasta | 15/16 | 0/16 |
| A4 `bdddeec7e` | Wysłanie grupy mimo braku obrońcy do wydzielenia | 8/8 | 0/8 |
| A5 `a8a866e94` | Zła decyzja przy porównaniu korzyści statusu z kosztem pozostawienia innego | 45/100 | 0/100 |
| A6 `1c29c7f4c` | Ocena członka grupy na podstawie stanu jej lidera | 200/200 | 0/200 |
| A7 `5ef95d886` | Promień zagrożenia oparty na zużytych punktach ruchu zamiast zasięgu w polach | 400/402 | 0/402 |

A1 zachowuje historyczny zapis według tabeli ulepszeń. Bufor mieści większą z obu tabel i jest wyzerowany. Nie odzyskuje wartości, których stary format nigdy nie zapisał. A2 zapamiętuje decyzję zwrotną przed ruchem, a przy wycofaniu rozkazu odnajduje żywą jednostkę i grupę po identyfikatorach. A4 dotyczy misji z wydzieleniem obrońcy. A5 sprawdza też istnienie promocji znoszącej status.

### Decyzje AI pod opcją 7

- **PF14** (`2d7e919ac`). Zwykły garnizon i fort mają do 4 tur drogi, brak minimum do 8, alarm do 10. Gdy pierwsze wyszukiwanie nie znajdzie pomocy w alarmie, tablica garnizonów może wrócić do większego limitu wywołującego. Zadowolenie ma 3 tury. Kontrola właściwości ma 3 tury lub 9 przy zagrożeniu albo prognozowanym braku wynoszącym co najmniej 20% zakresu operacyjnego. Krótsze limity pozostają w mocy. Dla typowego zlecenia broker sprawdza trasy najwyżej ośmiu najlepiej ocenionych kandydatów. Tablice ograniczają analogicznie liczbę zwykłych celów. Propozycje dla bliższych jednostek mają oddzielny budżet. W brokerze zmieniliśmy stacjonarne zlecenia wsparcia własnego miasta. Robotnicy i ruchome eskorty zachowują wcześniejsze zasady. Priorytet zwykłego zlecenia ograniczamy do 200, zagrożonej obrony podnosimy do co najmniej 500.
- **PF15** (`b6d435b78`). Zdrowy, pojedynczy obrońca lądowy na przyjętym posterunku we własnym spokojnym mieście potwierdza rozkaz przez dwie tury z trzech. Pełny przegląd zależy od tury i ID. Zagrożenie, widoczny wróg i obrażenia wymuszają ponowną ocenę. Wcześniejsze kontrole statusu i budowy pozostają aktywne. Zmiana przydziału lub ulepszenie mogą poczekać dwie tury.
- **PF16** (`7066f90dc`). Zapotrzebowanie wojskowe AI przestaje doliczać zadowolenie drugi raz. Odrębny wniosek wymaga dodatniego bonusu i niezadowolenia teraz lub po przewidywanym wzroście w ciągu trzech tur. Od 10 jednostek zapewniających zadowolenie liczy się tylko rzeczywiste niezadowolenie. Osobny próg 10 dla kontrolerów właściwości obejmuje obecnych i odpowiadających na wezwanie. Następny wymaga zagrożenia albo pozostałego braku co najmniej 5% zakresu właściwości. Żaden próg nie ogranicza liczebności obrony wojskowej ani nie usuwa jednostek.
- **PF17** (`dd1bd1b64`). Z dziesięcioturowej prognozy odejmujemy czas podróży. Jednostka dająca 2 punkty na turę po 8 turach drogi wnosi 4 zamiast 20. Kontrakt może kosztować jedną próbę trasy na jednostkę i cel w rundzie. Bieżąca lokalna produkcja do 3 tur uwzględnia stałe efekty po ukończeniu, pomija dostawy do innych miast. Dotychczasowe blokowanie duplikatów w kolejce działa oddzielnie. Tablica chroni dodatnie efekty Build Up i nadwyżkę miasta wysyłającego, uwzględnia wcześniejsze udane wyjścia przez tę tablicę w rundzie oraz szkodliwe efekty uboczne u odbiorcy. Prognoza opiera się na aktualnym trendzie. Nie symuluje zmian trasy ani całego Property Solver.

### Testy etapu A i PF14–PF17

Zestawy uruchamiano jako i386 pod QEMU. [SmartAI](../Test/SmartAI/garrison.cpp), [SmartSupport](../Test/SmartSupport/cases.inc) i CitySupport korzystają z kodu produkcyjnego i atrap świata. Nowe oczekiwania dotyczą celowych zmian AI.

| Próba | Przed zmianą | Po zmianie |
|---|---:|---:|
| PF14, rozbieżności z limitami garnizonu | 22/48 | 0/48 |
| PF14, rozbieżności z limitami właściwości | 15/36 | 0/36 |
| PF14, próby trasy brokera przy 256 nieosiągalnych kandydatach | 256 | 8 |
| PF15, pełne przeglądy jednego stabilnego obrońcy w 90 turach | 90 | 30 |
| PF16, błędne wnioski o zadowolenie | 2/6 | 0/6 |
| PF16, błędy progu kontrolerów | 2/9 | 0/9 |
| PF17, błędy prognozy i decyzji o wysłaniu | 14/16 | 0/16 |

Wyłączona opcja 7 zachowała 256 prób i 90 przeglądów. Ranking ośmiu kandydatów zgadzał się z pełnym stabilnym sortowaniem w 256 zestawach. PF15 sprawdzono dla 200 ID i 118 wyjątków bezpieczeństwa. Dodatkowo sprawdzono m.in. alarm poza 10 turami, wyczerpanie nadwyżki po pierwszym wyjściu, pięć odczytów jednej trasy kontraktu, przybycie do miasta i produkcję dla innego celu. CitySupport, garnizony i SmartSupport przeszły także kompilację i wykonanie z kontrolą niezdefiniowanego zachowania w trybie pułapek.

Wszystkie 35 zestawów `Test/*/test.py` przeszło po uzupełnieniu atrap gracza i brokera. Dotychczasowe wyniki ośmiu zestawów uruchomionych przed i po są zgodne po usunięciu czasów, metadanych ELF i nowych linii PF14–PF17. Macierze 384 i 51 scenariuszy są identyczne bajt w bajt z PF13. Panel BUG przeszedł 1024 ustawienia i 16 384 profile. Macierze sprawdzają integrację opcji, nie pełny przebieg rozgrywki.

DLL z Clang 23 i pełnym LTO ma format PE32 i386 LAA. Wszystkie 1315 eksportów z PF13 zachowało nazwy i numery. Identyfikator PDB `C248B7EE-5171-BEB0-4C4C-44205044422E` i wiek 1 odpowiadają DLL. Linker powtórzył 79 ostrzeżeń dotyczących starych danych debugowania, bez nowych względem PF13.

**Do sprawdzenia na Sunlight** pozostają rzeczywisty czas tury, liczba obrońców w drodze, miasta poniżej minimum, niezadowoleni mieszkańcy i rozkład przestępczości oraz chorób. Szczególnie ważne są regiony rozdzielone wodą i front wojenny. Przy ograniczeniu do ośmiu prób osiągalny dziewiąty kandydat może zostać pominięty. Progi 5% i 20% to ustawienia startowe. Zmniejszenie liczby prób w syntetyku nie prognozuje procentu przyspieszenia całej tury.

## PF10–PF13 na x86

Punktem odniesienia jest merge `2c4468a49` z [masterem b4751cee9](https://github.com/caveman2cosmos/Caveman2Cosmos/commit/b4751cee998e3b6f8c019197c1431051d4d0d9c7). Master zawiera nasze PR-y #1856–1859. Przy scalaniu zachowaliśmy nagłówek dla dziedzictw i opis przeliczenia siły jednostki z gałęzi optymalizacji. Nie zmienialiśmy liczby przełączników, formatu V5 ani modelu pracy wątku x86.

- **PF10** (`62b4e4d62`) działa niezależnie od opcji 8. Kiedy aktualna walidacja odrzuca trasę, oba generatory wymuszają ponowne zbudowanie drzewa, unieważniają koszty krawędzi grupy i zmieniają epokę pól. Samo odłączenie listy kroków zostawiało poprzedni węzeł końcowy, jeśli grupa nie ruszyła się ze startu. Zachowaliśmy sprawdzanie pola docelowego z naszej gałęzi. Ponowne wyszukanie może zmienić ruch AI i zwiększyć koszt po zablokowaniu trasy.
- **PF11** (`38d79a55b`) zawsze inicjalizuje dolne ograniczenie kosztu w `NewPathHeuristicFunc`. Domena bez własnej reguły dostaje bezpieczne zero. Dotychczasowe wzory dla lądu, morza i powietrza pozostały bez zmian.
- **PF12**, opcja 5 (`a6a40769a`), pomija brakujące tablice modyfikatorów ataku i obrony w `AI_genericUnitValueTimes100`. Odporność na obrażenia terenu wymusza ocenę terenu także bez tablicy procentów. Tablica istniejąca, nawet wypełniona zerami, nadal jest skanowana. Nie dodaliśmy cache ocen.
- **PF13**, opcja 6 (`38f235376`), wykorzystuje tę samą pojemność wektora kandydatów w jednym wywołaniu `doSpawns`. Przed każdym wyliczeniem zeruje długość, także gdy enumeracja od razu wróci. VC71 zwalnia pamięć przy `clear()`, dlatego używamy `resize(0)`. Największa pojemność pozostaje do końca wywołania. Nie współdzielimy pól między graczami ani turami.

### Sprawdzenie PF10–PF13

[Test regresji](../Test/PerformanceGuards/test.py) kompiluje fragmenty źródeł DLL z atrapami świata. Przed zmianami uruchomiliśmy te same próby na kodzie po scaleniu. Wyniki dotyczą QEMU i386.

| Próba | Przed | Po |
|---|---:|---:|
| PF10, stare drzewa po 16 odrzuconych trasach | 8 | 0 |
| PF11, pozostawiona poprzednia wartość w 808 wywołaniach | 200 | 0 |
| PF12, odczyty modyfikatorów w 3168 ocenach | 337 536 | 234 624 |
| PF13, powiększenia wektora przy 256 definicjach bez Size Matters | 1346 | 10 |
| PF13, ten sam test z Size Matters | 1251 | 10 |

Wszystkie 16 poprawnych tras zachowało drzewo. Dla promocji wyniki i flagi zgadzają się w każdej próbie (suma `304667780`). Dla spawnów zachowano kolejność kandydatów po testowym tasowaniu i stan testowego RNG (sumy `2593844644` i `1014080790`). W obu wariantach szczytowa pojemność wektora wyniosła 512 wskaźników, czyli 2 KiB na x86. W grze pojemność zależy od mapy. Liczby powiększeń zależą od biblioteki standardowej.

Dodatkowy mikrobenchmark bez liczników porównywał kod po scaleniu, OFF i ON w rotowanej kolejności na jednym rdzeniu. Podajemy medianę z 12 serii po 9 pomiarów CPU po rozgrzewce. Dla PF12 paczka 25 × 3168 ocen zajęła odpowiednio 26,07 / 24,73 / 22,83 ms. ON był szybszy od kodu sprzed zmiany w 8 z 12 serii. Dla PF13 paczka 48 × 256 definicji z naprzemiennym Size Matters zajęła 55,82 / 47,62 / 25,55 ms, z poprawą w 12 z 12 serii. Widoczny rozrzut między kodem bazowym i OFF ogranicza dokładność porównania. Test PF13 używa uproszczonej enumeracji i tasowania. W grze koszt skanowania mapy może dominować. Do sprawdzenia na Sunlight pozostają czas całej tury, zmiana przejścia po odkryciu przeciwnika, promocje z odpornością na teren i spawny po wczytaniu tego samego zapisu.

Oddzielna [poprawka dla mastera](https://github.com/nimek2/Caveman2Cosmos/commit/03b8be7694f98f8226573b4616358abe54df4ec7) odczytuje objętość grup z bieżącego stanu. Nasza gałąź już to robiła. Na masterze pierwsze zapytanie wypełniało tylko jeden z dwóch liczników wspólnego cache, a zmiana objętości bez zmiany składu nie była zgłaszana. Kosztem poprawności jest przejście po grupach przy zapytaniu o objętość. Test kolejności zapytań, zmiany objętości, pomijania grupy, zasięgu i zmiany celu wykazał 9 rozbieżności na 18 przed i 0 po. Oba nowe testy przeszły także z UBSan na x86.

Wszystkie 34 zestawy `Test/*/test.py` przeszły. Wyniki siedmiu zestawów uruchomionych także przed PF10 są zgodne po pominięciu pomiarów czasu i metadanych plików wykonywalnych. CSV z 384 scenariuszami i 51 wariantami rozszerzonymi są identyczne bajt w bajt z PF9. Panel BUG sprawdzono dla 1024 ustawień i 16 384 profili. Te testy sprawdzają współdziałanie opcji. Konkretne przypadki PF10–PF13 obejmuje osobny zestaw powyżej.

Kompilacja przyrostowa Clang 23 dla Windows x86 objęła sześć zmienionych plików C++ od PF9. Ponownie połączyliśmy 170 obiektów z Full LTO. DLL zachowała Large Address Aware, zasoby, 1315 nazw i numerów eksportów oraz zestaw ostrzeżeń linkera o symbolach starszych bibliotek CRT. Dopasowany PDB ma GUID `78F2A4D2-CB2B-2D42-4C4C-44205044422E`, wiek 1. Dla osobnej gałęzi transportu skompilowaliśmy trzy zmienione jednostki C++ bez linkowania całego mastera.

## PF8 i PF9 na x86

Punkt odniesienia to `65296a7c6`. Obie zmiany działają pod istniejącymi przełącznikami BUG. Nie dodają danych do V5 ani nowych cache’y.

- **PF8, opcja 5 Smart Unit Processing**, [f8bb5a2ec](https://github.com/nimek2/Caveman2Cosmos/commit/f8bb5a2ec1791e23bdef5ded9630899cd851d295). Master i nasza gałąź pomijały już kopiowanie wskaźników w grupach bez jednostek oczekujących na usunięcie. [CvSelectionGroup::doDelayedDeath](../Sources/CvSelectionGroup.cpp) łączy teraz sprawdzenie walki i odroczonej śmierci w jednym przebiegu po grupie. Aktywny timer misji lub walka dowolnego członka nadal blokuje usuwanie. Same jednostki tymczasowe nie powodują utworzenia kopii. Przy przekroczeniu zapisanej długości listy odkładamy usuwanie, aby uniknąć ponownego przetworzenia tego samego wskaźnika. Zabezpieczenie dotyczy tego przebiegu i nie naprawia uszkodzonej listy. Właściwe usuwanie nadal korzysta z `units_safe()` i ponownie sprawdza każdy wpis. Obsługa ładunku w `CvUnit::killUnconditional` pozostaje bez zmian.
- **PF9, opcja 8 Smart Pathfinding**, [f9140b34a](https://github.com/nimek2/Caveman2Cosmos/commit/f9140b34a1dd6da8cb2e0d9503cdaa46160fdb20). [PathQueue::discard](../Sources/CvPathGenerator.h) opróżnia wektor kolejki przy resetowaniu wyszukiwania w obu wariantach [generatora ścieżek](../Sources/CvPathGenerator.cpp). Biblioteka MSVC 7.1 w zestawie Clang 23 zwalnia bufor po przypisaniu pustej kolejki. Wybraliśmy `resize(0)`, które w tym zestawie zachowuje pojemność. Właściwe przeszukiwanie, rozstrzyganie remisów według kolejności wstawiania i reset numeracji pozostały bez zmian. Po wyłączeniu opcji 8 kolejka jest nadal opróżniana przez kolejne `pop()`.

### Sprawdzenie PF8 i PF9

| Test syntetyczny i386 | Przed | Po |
|---|---:|---:|
| [PF8](../Test/SmartUnitProcessing/deaths.cpp), przebiegi po liście w 10 tys. prób bez zgonów | 20 000 | 10 000 |
| PF8, kopie listy w 10 tys. prób ze śmiercią wyłącznie jednostki tymczasowej | 10 000 | 0 |
| [PF9](../Test/PerformanceFinal/queue.cpp), porównania podczas odrzucania 11 157 wpisów w 512 wyszukiwaniach na siatce | 38 372 | 0 |
| PF9, porównania podczas odrzucania 1 985 150 wpisów ze 100 dużych kolejek | 25 882 257 | 0 |

PF8 sprawdza także walkę w dalszej części grupy, licznik misji, zmianę listy podczas usuwania, zachowanie kolejności, pustą grupę i przekroczenie długości listy. PF9 używa komparatora i kolejki z DLL w syntetycznym wyszukiwaniu na siatce o ośmiu kierunkach ruchu. Porównano pełną kolejność pól i przypadki bez drogi. Sumy kontrolne tras i kolejności zdjętych elementów to odpowiednio `2692044450` i `1007685329` w obu wariantach. Pojemność kolejki po opróżnieniu była zachowana. Testy obu etapów przeszły również z UBSan.

W oddzielnej próbie zmierzyliśmy całe 512 syntetycznych wyszukiwań z funkcji `routes()` pod QEMU i386, bez zliczania porównań w komparatorze. Po rozgrzewce wykonaliśmy 12 par ze zmianą kolejności OFF i ON. Mediany wyniosły 52,65 i 51,04 ms CPU. W 10 z 12 par wariant ON był szybszy. Pomiar obejmuje krótki test kolejki na sztucznej mapie 19 × 19. Nie obejmuje kosztów ruchu i logiki AI w silniku.

W teście skrajnym pod QEMU i386 mediana siedmiu pomiarów CPU samego opróżniania 100 dużych kolejek wyniosła 653,238 ms przy wyłączonej opcji i 0,524 ms przy włączonej. Test zlicza porównania i celowo przerywa wyszukiwania z niemal pełną kolejką. Wynik po zmianie jest bliski kosztowi odczytów zegara. Zysku w turze Sunlight nie znamy. W grze trzeba porównać te same ruchy, czas fazy jednostek oraz całej tury w czterech kombinacjach opcji 5 i 8 przy pozostałych ustawieniach bez zmian.

Przed zmianami przeszło siedem zestawów x86 związanych z jednostkami i wyznaczaniem tras. Po zmianach przeszły wszystkie 33 zestawy `Test/*/test.py`, w tym [SmartUnitProcessing](../Test/SmartUnitProcessing/test.py) i [PerformanceFinal](../Test/PerformanceFinal/test.py). Pliki CSV z 384 scenariuszy i 51 wariantów rozszerzonych są identyczne bajt w bajt z wynikami DS7. Panel BUG sprawdzono dla 1024 ustawień i 16 384 profili.

Kompilacja kontrolna Windows x86 objęła wszystkie 170 jednostek C++ z Clang 23, /O2 i Full LTO. Plik PE32 z Large Address Aware zachował 1315 nazw i numerów eksportów z DS7. Ostrzeżenia dotyczące starych rekordów debugowania CRT 7.1 są takie same jak przy DS7. GUID PDB tej kompilacji to `6711E841-DBDF-DCDE-4C4C-44205044422E`, wiek 1. Do analizy awarii użyj symboli odpowiadających badanej DLL.

## Diagnostic Saves DS1–DS7 na x86

[Instrukcja zbierania raportu i opis kolumn](DiagnosticSaves.md) · [Test diagnostyki](../Test/DiagnosticSaves/test.py) · [Odtwarzanie zapisów](../Tools/RestoreDiagnosticSave.py)

W **BUG → General → AutoSave** domyślnie włączone są `AutoSave__DiagnosticSaves` i `AutoSave__UseBackgroundSaves`. Rozszerzenie `AutoSave__ExtendedDiagnostics` jest domyślnie wyłączone. Zachowaliśmy dziesięć dotychczasowych przełączników wydajności. **Diagnostyka korzysta wyłącznie z V5 w grze jednoosobowej**. Przy wyłączonym zapisie w tle i w multiplayerze zwykłe zapisy zachowują swój format, diagnostyka pozostaje nieaktywna. `4aff7bf1e` sprawdza wersję faktycznie zapisaną w `CvInitCore` przed oddaniem migawki workerowi. `0a19f0958` obejmuje również początkowy zapis nowej gry i aktualizuje numer tury po publikacji.

| Etap | Commit | Zakres |
|---|---|---|
| DS1 | `30a2ded03` | Osiem ostatnich tur sesji, pełny najnowszy zapis, niezależne różnice blokowe starszych plików lub pełne pliki. ZIP32 z CRC i podmianą gotowego archiwum. Własny format różnic DS01. |
| DS2 | `252298cb9` | Identyfikacja DLL i symboli, suma zasobów, opcje, RNG, viewport, 16 faz tury, czasy Fluid, autozapisu i wywołań Pythona. |
| DS3 | `9c352ef51` | 16 384 zdarzenia, rozkazy, popupy, zmiany viewportu i zewnętrzny proces x86 obsługujący zrzut awarii oraz ZIP. |
| DS4 | `f2c3db999` | Pamięć prywatna, rezydentna, wolna przestrzeń adresowa, największy ciągły blok, fragmentacja, błędy alokacji i liczba obiektów graficznych. |
| DS5 | `b4edceb55` | Czasy graczy, miast, decyzji jednostek i pathfindera, po 20 najdłuższych wywołań, iteracje i nieudane wyszukiwania. Czasy zagnieżdżone mogą na siebie zachodzić. |
| DS6 | `966c89627` | Wskaźniki pracy dla dziesięciu opcji. Po co najmniej czterech próbkach przekroczenie dwukrotnej mediany poprzednich 32 tur i jednocześnie mediany o ponad 500 ms włącza szczegóły Pythona na trzy kolejne tury. |
| DS7 | `92afda7eb` | Podczas End Turn po 30 s bez postępu do trzech prób zrzutu na sesję w odstępach co najmniej 5 s. Monitor pozostawia grę uruchomioną. Zabezpieczona poprzednia lista tur w razie przerwania aktualizacji. |

**Dystrybucja.** Umieść `C2CDiagnostics.exe` obok `CvGameCoreDLL.dll` w Assets. Zachowaj pasujący PDB do każdego wydania. Bez pomocnika wątek autozapisu może spakować zapis, ale traci zewnętrzne pomiary i obsługę zrzutów. Zgłoszenie wymaga numeru tury i lokalnego `Saves\single\Diagnostics\C2C-...\Diagnostic.zip`. Zrzuty mogą zawierać dane prywatne. Wysyłka jest ręczna. Po wczytaniu starej gry do pierwszego udanego zapisu potrzebny może być też plik wejściowy. Odtworzenie czynności pozostaje ręczne. Historia zdarzeń może się zawinąć wcześniej niż historia zapisów.

**Koszt.** Dla tur objętych zwykłym autozapisem obie funkcje korzystają ze wspólnej serializacji po publikacji świata. Pozostałe tury wymagają dodatkowej serializacji V5 również wtedy, gdy gracz ustawił zerowy interwał zwykłych zapisów. Kompresja kontenera i tworzenie ZIP-a są oddzielnymi pracami w tle. Pełne kopie pozostają obok ZIP-a. Starsze sesje pozostają na dysku. Najgorszy przypadek obejmuje osiem kopii, bieżący ZIP, jego zamiennik i zrzuty. Struktura współdzielona x86 ma 1 573 488 B, DLL ma także statyczny bufor awaryjny.

**Weryfikacja.** Punktem odniesienia jest `be1779815`. Przed zmianą przeszło 10 zestawów, po zmianie 33, w tym powtórzone 10 z tymi samymi komunikatami PASS. Dodatkowo sprawdzono 1024 ustawienia BUG i 16 384 profile. Porównanie 384 scenariuszy i 51 wariantów pełnej macierzy dało identyczne pliki CSV względem PF7. Testy diagnostyki uruchomiono także z kontrolą niezdefiniowanego zachowania. Wymuszono awarię publikacji, przerwaną aktualizację listy, rotację zdarzeń, brak miejsca w ciągłym obszarze i przepełnienie licznika czasu. Wszystkie osiem plików odtworzono bajt w bajt. Test pakowania używa zastępczych plików zrzutów.

| Syntetyczny pomiar CPU i386 pod QEMU | Przed lub wyłączone | Po lub włączone |
|---|---|---|
| 16 zapisów bufora po 4 MiB, bez pakowania | 14,661 ms | 14,589 ms, ta sama suma 1282336128 |
| Sama agregacja 100 tys. wyników wyszukiwania | 20,934 ms | 22,533 ms, ta sama suma 3347632640 |
| 40 graczy, 4000 decyzji, 12 tys. wyszukiwań, pomiar czasu i zdarzenia | 38,679 ms | 55,654 ms, ta sama suma 3595909820 |
| ZIP, 8 × 1 MiB, dużo wspólnych bloków | bez archiwum | 26,90 ms, 2 153 470 B |
| ZIP, 8 × 4 MiB, brak wspólnych bloków | bez archiwum | 156,766 ms, 33 555 590 B |

W tabeli podano mediany pięciu uruchomień po wdrożeniu, z wyjątkiem pojedynczej początkowej próby zapisu bufora. Każda próba z 40 graczami obejmuje dziewięć naprzemiennych pomiarów każdego wariantu. To krótka pętla z emulacją zegara zamiast Windows QPC. Narzut ok. 17 ms w tej próbie jest istotny. Nie potwierdzono progu 1% dla gry. Kosztu CPU pomocnika nie należy dodawać wprost do opóźnienia widocznego dla gracza.

**Kompilacja kontrolna.** Clang 23.1.8, 170 jednostek C++, /O2, Full LTO, LLD 23, Xerces z Clang 19. DLL i monitor to Windows PE32 i386. Wszystkie 1315 nazw i numerów eksportów DLL jest zgodne z wcześniejszą kompilacją kontrolną. LLD pominął część starych rekordów debugowania z biblioteki CRT 7.1. Sprawdzono zgodność identyfikatora RSDS i wieku PDB z DLL oraz odczyt symboli diagnostycznych. Zestaw testowy z tej sesji ma GUID PDB `1287FB47-DFAB-8051-4C4C-44205044422E`, wiek 1. Każda ponowna kompilacja wymaga własnego pliku symboli.

**Kolejny pomiar w Windows.** Na tym samym Sunlight porównaj włączoną i wyłączoną diagnostykę z V5, identycznym harmonogramem zwykłego autozapisu i dziesięcioma aktywnymi opcjami. Osobno porównaj turę ze zwykłym autozapisem oraz bez niego. Sprawdź czas do odzyskania kontroli, czas serializacji, pamięć, zajętość dysku, RNG i ponowne wczytanie tur z ZIP-a. Na kopii sprawdź prawdziwy CTD, odczyt stosu z PDB, zablokowany End Turn i oczekiwanie na decyzję gracza w popupie. Testy syntetyczne nie uruchamiają silnika ani systemowej usługi zrzutów Windows.

## Zapis V5 i autozapis x86

- [Port V5](https://github.com/nimek2/Caveman2Cosmos/commit/531e7af6a) korzysta z formatu gałęzi `performance-final` (`b957f3c5e`). Osobny przełącznik **BUG → General → AutoSave → Use background autosaves** (`AutoSave__UseBackgroundSaves`) jest domyślnie włączony. W grze jednoosobowej wybiera V5 dla zapisu ręcznego, szybkiego i automatycznego. Po wyłączeniu oraz w multiplayerze obowiązuje V4. [CvInitCore](../Sources/CvInitCore.cpp) rozpoznaje V4, oznaczone V5 i tagowaną wersję rozwojową 15 niezależnie od preferencji.
- **Starsza DLL znająca wyłącznie V4 nie otworzy V5.** Zachowaj oryginał. Aby utworzyć kopię V4, wczytaj plik w aktualnej DLL, wyłącz opcję i zapisz pod nową nazwą. Zgodność między gałęziami zależy także od XML i pól rozgrywki.
- V5 pakuje rekordy jednostek i pól, zapisuje tylko różnice w tablicach modyfikatorów, pomija zerowe tabele gracza i grupuje wydarzenia powtórki. Zachowaliśmy bieżące struktury symulacji, 57 pól miasta, stan faz tury i rozdzielenie dróg od kolei. Dawne domyślne modyfikatory walki odtwarzamy przy wczytywaniu. Poprawka `c91ebb62b` oddziela odczyt liczników dowódców lądowych i morskich.
- [BackgroundAutoSave](../DevExtras/BackgroundAutoSave.md) wykorzystuje wewnętrzny wątek x86. Główny wątek serializuje spójny stan. Worker kompresuje dane i podmienia gotowy plik. Brak możliwości uruchomienia workera oznacza zapis przez silnik w wybranym formacie. Autozapis cykliczny respektuje `AutoSaveInterval` i `MaxAutoSaves`. Zapis początkowy pozostaje poza rotacją. `42df6bcbc` odracza także autozapisy z Pythona do publikacji świata Fluid. Zewnętrzny monitor x86 i historia tur należą do Diagnostic Saves.
- [Test zapisu](../Test/SaveFormat/test.py) uruchamia fragmenty kodu DLL na strumieniu w pamięci. Przeszedł na i386 pod QEMU oraz z ASan i UBSan. Dla 4096 syntetycznych tablic po 1024 liczby i od 0 do 16 niezerowych pozycji odtworzono identyczne dane. Sam ładunek tablic przed kompresją wyniósł 16 777 216 B w V4 i 262 080 B w V5. Proporcja dotyczy wyłącznie tej próbki.
- Przed zmianami przeszło 27 zestawów, po zmianach 28. Wyniki trzech macierzy PerformanceIntegration są identyczne bajt po bajcie, w tym 512 konfiguracji × 3 scenariusze × 120 rund. Test panelu obejmuje 1024 ustawienia oraz 16 384 profile. Fluid sprawdza też opóźnianie i anulowanie autozapisu z Pythona.
- Kompilacja kontrolna objęła 170 jednostek C++ przy użyciu Clang 23.1.8, /O2 i Full LTO. LLD 23 zlinkował DLL Windows PE32 i386 z zasobami i Large Address Aware. Wszystkie 1315 nazw i numerów eksportów zgadza się z wcześniejszą DLL kontrolną. Xerces pochodzi z osobnej kompilacji Clang 19.
- Do potwierdzenia w grze pozostaje przejście Sunlight V4 → V5 → V4 na osobnych plikach. Po każdym wczytaniu sprawdź czwarty pierścień miasta, drogę pod koleją, efekty stosu, stan kolejnej aktywacji oraz autozapis podczas Fluid. Zmierz osobno czas blokady interfejsu, czas do pojawienia się gotowego pliku i jego rozmiar. Testy syntetyczne nie uruchamiają EXE ani przechwytywania jego strumienia.

## Rzeczywista kolejność tury z opcją 2

1. [CvGame::doTurn](../Sources/CvGame.cpp) uzgadnia zaległe szlaki, przetwarza umowy, zespoły, Property Solver i mapy, następnie barbarzyńców i spawny. Obsługa map dodatkowych ma osobną ścieżkę.
2. Po zmianie licznika pierwsza normalna aktywacja uruchamia [TurnBatch](../Sources/TurnBatch.inl). [Round::run](../Sources/TurnBatch.h) przechodzi po wszystkich uprawnionych graczach kolejno dla `ECONOMY`, `POLICY`, `DIPLOMACY` i `FINALIZE`. W gospodarce uczestniczy też gracz ludzki. Unieważnione umowy mogą wymusić kolejną kontrolę.
3. [CvPlayer::setTurnActive](../Sources/CvPlayer.cpp) zużywa znacznik rozliczenia danego gracza, odświeża potrzeby garnizonów AI i wywołuje `doTurnUnits()`. Przy testach zapisu w środku rundy sprawdzaj znaczniki rozliczenia oraz oczekujące szlaki. Powtórne rozliczenie gospodarki byłoby błędem.
4. `CvGame::updateMoves()` obsługuje misje, `AI_unitUpdate()` i Contract Broker. [SmartUnits::resume](../Sources/SmartUnitProcessing.inl) porządkuje grupy po priorytecie i ID. Po przerwaniu wraca do grupy, sprawdza reaktywacje i może odrzucić kolejkę po zmianie składu. [AI_movementPriority](../Sources/CvPlayerAI.cpp) zachowuje m.in. myśliwce przed bombowcami i bombardowanie przed zwykłym atakiem.
5. Aktywacja kolejnych cywilizacji pozostaje sekwencyjna. `CvGame::update()` może wykonać do 17 przebiegów w jednym wywołaniu przy aktywnym Minimize AI Turn Slices i spełnionych warunkach. Liczba przebiegów sama nie określa czasu oczekiwania na EXE.

## Co wolno współdzielić

| Obszar | Zakres i warunki ważności |
|---|---|
| [Reguły XML](../Sources/RuleIndex.inl) i wycena budynków | Wspólne są uporządkowane ID i stabilne składniki. Dwie ścieżki wyceny uwzględniają wymagane budynki i dostarczane surowce, zbiorcza zachowuje wszystkie jednostki z `TrainCondition`. Populacja, okolica, lokalne zasoby, technologia, skalowanie i legalność produkcji pozostają zależne od kontekstu. |
| [Jednostki](../Sources/UnitValuation.inl) | Profile klas i odwrotne indeksy ograniczają skany. Opcje 4 i 5 współdzielą część wycen ról, 5 i 7 wyceny leczenia, 8 ogranicza sprawdzanie ulepszeń. Zachowaj kolejność XML, reguły remisów i moment zaokrągleń. |
| [Złoża](../Sources/BonusQueries.h) i [mapa](../Sources/SmartMap.inl) | Przy pierwszej budowie indeksu lądu każdy typ surowca otrzymuje posortowaną listę ID pól. `CvPlot::setBonusType` zmienia tylko odpowiednie listy po pojawieniu się, zamianie lub wyczerpaniu złoża. Technologia lub wymuszone ujawnienie poprzedza sprawdzanie pól. Odróżniaj odkrycie, aktualną widoczność i fizyczny dostęp. |
| [Zagrożenie](../Sources/DangerSectors.h) | Sektory 8 × 8, osobna warstwa widoczności zespołu, obsługa zawijania i niepełnych sektorów. Zwykłe zapytania o zagrożenie do promienia 4 korzystają z lokalnej generacji. Większe stosują szersze unieważnianie. |
| [Misje](../Sources/TurnIndexes.inl) | Dla konkretnego typu i pola można przechować liczbę jednostek. Objętość ładunku i najbliższą odległość czytaj z aktualnych grup, bo zmieniają się bez zmiany celu. Indeks po polu włącza się po przekroczeniu progów opłacalności. |
| [Właściwości](../Sources/CvPropertySolver.cpp) i [rozprzestrzenianie](../Sources/CitySpread.inl) | Zachowaj kolejno propagację, interakcje i źródła, w każdej fazie predykcję i korektę. Dwie tablice po 256 wpisów mają ważność ograniczoną do fazy. Religie i korporacje mogą dzielić dane wejściowe w obrębie swojej fazy. Między fazami sieć może się zmienić. Zachowaj siłę źródeł, kolejność losowań i reguły zaniku. |

### Trzy różne rodzaje ponownego użycia drogi

- **Łączność i odległość.** [SmartPath](../Sources/SmartPath.inl) uwzględnia tunele między masami lądowymi i miasta, forty oraz ulepszenia przepuszczające statki między akwenami. Filtry granic zależą od zespołu, umów, wojny i rodzaju jednostki. Pokój sam nie zapewnia otwartych granic. StepFinder może pamiętać geograficzną odległość między miastami. Ostateczna trasa i prawo wykonania pracy wymagają własnych sprawdzeń.
- **Kontynuacja marszu.** [TravelCache](../Sources/TravelCache.inl) może zachować pozostałe kroki kwalifikującej się misji `MISSION_MOVE_TO` do trzech kolejnych tur. Limity to 1024 trasy, 64 kroki i 32 członków grupy. Sprawdzaj geografię, politykę, skład i legalność ruchu. Koszty taktyczne oraz czas dojścia wymagają bieżącej oceny.
- **Zbiór osiągalnych pól.** [ReachReuse](../Sources/ReachReuse.inl) i [CvReachablePlotSet](../Sources/CvReachablePlotSet.cpp) przy 5 + 6 + 8 współdzielą mapę dla zgodnych pojedynczych jednostek, startu, profilu, flag i promienia 1–12. Sprawdzają wersje regionalne, wrażliwe krawędzie i wcześniejsze odmowy przejścia. Limit to 48 wpisów, 4096 rekordów pól łącznie i 1024 próby przejścia na wpis. Lokalna pamięć 16 grup jest osobna. Oznaczenia ataku, eksploracji i plądrowania są prywatne. Rozszerzenie zasięgu oddziela współdzieloną mapę. Usunięcie wpisu nie może unieważnić iteratorów aktywnego czytelnika.

### Przydział zadań i skoki czasu

[Dispatch](../Sources/SmartDispatch.inl) wyszukuje zadania w kolejnych pierścieniach 2, 4, 8, 16, 32 pól i dalej. W obrębie pierścienia liczą się odległość, stabilne ID i wartość zadania. Zadanie może wskazać bliższą dostępną grupę. Nominacja daje pierwszeństwo, dopiero misja rezerwuje pracę. Pilna obrona może sprawdzać dalsze pierścienie.

Miasta i forty zgłaszają braki obsady. Odcięta grupa może [poprosić o transport](../Sources/SmartTransport.inl) i czekać z kontrolą zagrożenia. [Wsparcie](../Sources/SmartSupport.inl) obejmuje m.in. przestępczość, choroby i uzdrowicieli. Dalsze mechanizmy to [przydziały specjalistów](../Sources/SmartAssignments.inl), [miasta zbiórki](../Sources/Staging.inl), [odwrót i leczenie](../Sources/Retreat.inl) oraz [wyszukiwania taktyczne](../Sources/TacticalSearch.inl).

[UnitWork](../Sources/UnitWork.h) ogranicza wybrane kosztowne wyszukiwania między kompletnymi kandydatami. Pierwszy budżet to 256 wywołań lub 100 000 iteracji, następne próby mają 2× i 4× budżetu, czwarta jest pełna. Nie zapisuj odroczenia jako dowodu braku drogi. Czas zegarowy służy do diagnozy. Nadal możliwe są kosztowne pojedyncze decyzje.

## Historia zmian ważnych dla regresji

Skróty commitów pozwalają sprawdzić konkretne zmiany przez `git show <SHA>`. Wcześniejsze oznaczenie „opcja 9” może wskazywać pathfinding. Od `8dc3356` jest to opcja 8.

| Rewizje | Co już zrobiono |
|---|---|
| `2aa704a`, `b3e2588`, `dcd389f`, `3a90637`, `5919504` | Spójność terenu, prawa przejścia, [wyszukiwania pomocnicze w DLL](../Sources/SmartFinder.inl), StepFinder i kontynuacja marszu. Przy analizie `generatePath` sprawdź konkretną ścieżkę w [CvSelectionGroup.cpp](../Sources/CvSelectionGroup.cpp) i [CvPathGenerator.cpp](../Sources/CvPathGenerator.cpp). Samo wywołanie nie dowodzi przejścia do EXE. |
| `883e3cb`, `abea1c3`, `685b6a3`, `20dcbe2`, `f639637`, `cc907f7` | Wsparcie, kontrakty, ograniczanie skoków czasu, zbiórki, odwrót i taktyka. |
| `1811256`, `976d16e`, `13ad9b2` | Promocje, kolejki ulepszeń, ograniczenie skanów jednostek i poprawka usuwania elementów w Contract Brokerze. |
| `96a1e7e`, `19ab814` | Wersjonowanie zasięgu, sprawdzanie ważności lokalnych wyników i ochrona aktywnych czytelników przed usunięciem wpisu. |
| `c0ea473`, `77b5fb9` | Usunięcie starych predykcji z bufora korekty Property Solvera, następnie optymalizacje właściwości, religii i korporacji. |
| `493b7ab`, `dc4c8a5`, `3f2134b` | Złoża, reguły XML, wyceny budynków i integracja z macierzą dziewięciu ustawień. |
| `ba626a5`, `6c3f988`, `dd617db`, `0051c34` | Naprawa wyceny oblężniczej zależnej od obcych definicji jednostek, współdzielenie wycen ról, zachowanie ułamków siły promocji do końcowego zaokrąglenia i kolejne zastosowania indeksów. |
| `72cc216` | Osobna poprawka misji transportowych. Wynik zależał od kolejności pytań o liczbę i objętość. Usunięcie jednostki mogło zwiększać objętość, a po ruchu odległość mogła być nieaktualna. Poprawka działa przy każdym ustawieniu. |
| `02b2ca5`, `95aa2ef`, `45ef8ed` | Indeksy jednostek dla dwóch wycen budynków, ponowne użycie pamięci Property Solvera, współdzielenie zweryfikowanej mapy zasięgu bez ponownego wstawiania pól. |

## Jak czytać wyniki

**Sunlight88** to duży zapis z [postu 28](https://forums.civfanatics.com/threads/performance-x36-times-faster-and-beyond-less-memory-usage.705412/post-17010530). Zawiera 13 824 pola, 382 miasta, 42 aktywne sloty z NPC, 14 671 rekordów jednostek i 1200 rekordów umów. [Histogram grup](../Test/SmartUnitProcessing/groups.txt) po filtracji współrzędnych obejmuje 14 630 jednostek w 10 603 grupach, w tym 8690 grup w slotach AI 1–39. Scenariusze syntetyczne korzystają z części tych danych oraz generowanych zdarzeń. Instrukcja [ekstrakcji zapisu](PhasedTurns.md#portable-checks) wymaga oryginalnego pliku lub ZIP. Nie zakładaj, że nowa sesja ma lokalne zapisy Sunlight albo Snofru.

**Punkty odniesienia właściciela** to około 40 s na turę na masterze i około 9 s na lokalnym PerformanceFinal. Brakuje kontrolowanego porównania tych dwóch wersji i obecnego forka na tym samym sprzęcie, zapisie i ustawieniach. Nie obliczaj czasu pełnej tury przez sumowanie mikrotestów.

### Wcześniejsze testy syntetyczne

Poniższe dane pochodzą z prac zakończonych na `45ef8ed`. Testy C++ na Linuksie korzystają z metod DLL i uproszczonych obiektów gry. Poprawność sprawdzano względem wyników referencyjnych odpowiednich dla danej zmiany.

| Próba | Przed | Po | Znaczenie |
|---|---:|---:|---|
| Transport | 82 błędy na 116 sprawdzeń | 0 na 116 | Obie kolejności zapytań, ruch, zmiana objętości i celu, pominięcie grupy, usunięcie jednostki, indeks włączony i wyłączony |
| Wycena budynków, bazowy XML | 622 115 sprawdzeń w pełnym przebiegu | 1837 w podstawowym lub 54 888 w zbiorczym | Dwa odrębne przebiegi. Porównano kolejność i kompletność kandydatów, bez opcjonalnych modułów XML |
| Property Solver, 4 syntetyczne rundy | 112,81 ms | 79,05 ms | Mediana 9 pomiarów względem poprzedniej optymalizacji. Identyczne 1 831 696 bajtów śladu dla każdej z 8 konfiguracji opcji 4–6 |
| Alokacje w osobnym pomiarze testu solwera | 859 029 | 621 169 | Liczba alokacji w procesie testowym, bez przeliczenia na zużycie pamięci DLL |
| Zasięg, 1024 aktywacje ze wspólnego startu | 7,97 ms | 0,59 ms | 1023 trafienia |
| Zasięg, 256 startów po cztery grupy | 7,14 ms | 2,93 ms | 768 trafień |
| Zasięg, 1024 różne starty | 9,00 ms | 8,95 ms | Brak trafień i wyraźnej korzyści |

Czasy zasięgu to mediany 12 naprzemiennych par uruchomień względem `0051c34`. Każde uruchomienie mierzyło siedem serii. Dla 1087 zapytań obie rewizje dały sumę kontrolną `3287473304`. Tryb weryfikacji porównał 527 trafień z pełnym wyszukiwaniem bez rozbieżności.

Przeszło 25 zestawów `Test/*/test.py`. Macierz obejmowała 512 kombinacji dziewięciu opcji × 3 scenariusze × 120 rund. Osobno sprawdzono mapowanie 8192 starych profili oraz 51 scenariuszy wybranych ustawień wewnętrznych. Testy zasięgu, czasu życia wyników, misji, indeksów XML i solwera przeszły z ASan i UBSan oraz kontrolą wycieków. Te testy nie rozstrzygają jakości AI, zgodności rzeczywistych zapisów ani wydajności DLL Windows.

### Polecenia do odtworzenia

Z katalogu głównego repozytorium, z Pythonem 3, Git i g++ obsługującym C++14. Potrzebna jest historia wskazanych commitów. Szczegóły znajdziesz w [instrukcji integracji](../Test/PerformanceIntegration/README.md) oraz w [opisie testów właściwości](../Test/PropertySpread/README.md).

```sh
python3 -B Test/FluidEndTurn/test.py
python3 -B Test/PerformanceFinal/test.py
python3 -B Test/PerformanceGuards/test.py
python3 -B Test/CitySupport/test.py
python3 -B Test/PathOwnership/test.py --compare  # wymaga f5c598dde i b957f3c5e z performance-final
python3 -B Test/DecisionChecks/test.py --compare  # wymaga f5c598dde
python3 -B Test/Staging/test.py --compare-pf17
python3 -B Test/TurnIndexes/test.py
python3 -B Test/RuleIndex/test.py --before 493b7ab --xml
python3 -B Test/PropertySpread/correction.py
python3 -B Test/PropertySpread/test.py --only properties --optimized-before --before 0051c34 --repeat 9
python3 -B Test/ReachReuse/test.py --before 0051c34
python3 -B Test/ReachReuse/lifetime.py --strict
python3 -B Test/SmartMapProcessing/bonuses.py --before 19ab814
python3 -B Test/UnitValuation/test.py --xml --bench
```

Test misji uruchamia aktualne sprawdzenia regresji. Test zasięgu daje jedną serię porównawczą. Do testu integracyjnego użyj tymczasowego katalogu na wyniki.

```sh
out=$(mktemp -d)
t=Test/PerformanceIntegration
python3 -B "$t/controls.py"
python3 -B "$t/review.py" . > "$out/base.csv"
python3 -B "$t/verify.py" "$out/base.csv"
python3 -B "$t/review.py" . --all > "$out/all.csv"
python3 -B "$t/verify.py" "$out/base.csv" --all "$out/all.csv"
python3 -B "$t/review.py" . --groups > "$out/groups.csv"
python3 -B "$t/verify.py" "$out/base.csv" --groups "$out/groups.csv"
```

## PerformanceFinal z forum

Na forku zachowano [niezależny import Developers-Core](https://github.com/nimek2/Caveman2Cosmos/tree/b957f3c5eb95b0461395869bc08cce9403038344) z [wątku CivFanatics](https://forums.civfanatics.com/threads/performance-x36-times-faster-and-beyond-less-memory-usage.705412/), gałąź `performance-final`. Manifest wydania Clang23 LTO podaje `6098e13e6` oraz bazę SVN r11689, Git `dab4823fe`. Nie scalano tej gałęzi z gałęzią optymalizacji.

### Co zmieniło scalenie mastera

- Przy ponownej ocenie PerformanceFinal uwzględnij obecne już indeksy pól właściciela i granic, ograniczenie skanów handlu przy wycenie technologii, obliczanie lokalnej gęstości spawnów w jednym przejściu oraz cofanie blokady według zapamiętanych pól i drużyn. Sprawdź bilans po wczytaniu i zmianie wojny w grze.
- Przed kolejnymi zmianami pathfindera zmierz liczbę wyszukiwań po filtrach ataku i bezpieczeństwa. Master wprowadził też cache siły atakujących, stabilne rozstrzyganie remisów oraz haszowanie współrzędnych. Współdzielenie wyników zasięgu pozostaje po stronie naszych opcji.
- Szybki odczyt zagrożenia sprawdza wersję sektora. Listy miejsc pod miasta zależą od aktualnej mapy. Zmiana drogi pod koleją unieważnia koszty ruchu nawet wtedy, gdy widoczny typ trasy pozostaje ten sam. Indeksy jednostek i warunki budowy uwzględniają wszystkie wpisy `PrereqAndBonuses`.
- Kontrola po scaleniu objęła 25 zestawów `Test/*/test.py`, RuleIndex i UnitValuation z XML, test warstw kolei z g++, CvSafetyPruning i macierze PerformanceIntegration. Przeszło 512 konfiguracji × 3 scenariusze × 120 rund, a także 384 przypadki bazowe i 51 rozszerzonych. Poprawki testów `e8790c13d` i `66726d295` obejmują powiadomienia o zmianach tras i wymagania surowców w modelu odniesienia. Wyniki historyczne powyżej dotyczą wcześniejszego kodu. Testy syntetyczne nie potwierdzają kompilacji DLL pod Windows, zgodności zapisów ani siły AI na Sunlight.

### Integracja Fluid End Turn

- Wykorzystaliśmy z PerformanceFinal obsługę wejścia, wywołania silnika, przekazywanie GIL, kolejki i podgląd miast. [Generator](../Tools/GenerateWorldTurnBridge.py) obejmuje 588 metod w 13 interfejsach. Autozapis po publikacji obsługuje istniejący BackgroundAutoSave.
- [Warunki startu](../Sources/CvGame.cpp) sprawdza `canPlanWorldTurn`. Eksperymentalna opcja jest domyślnie włączona i należy do przycisku włączającego wszystkie optymalizacje. Wymaga zwykłej gry jednoosobowej na Ziemi z człowiekiem w pierwszym żywym slocie. W trakcie podglądu wątek symulacji jest zatrzymany. Buforowane rozkazy przechodzą do wykonania po rozliczeniu. Brak nowego formatu zapisu.
- Przed integracją przechodziło 25 zestawów, po niej 26. [Test Fluid](../Test/FluidEndTurn/test.py) obejmuje 120 cykli z podglądem, brak wejścia, okna dialogowe, kolejność rozkazów i autozapisu, anulowanie, awarie startu i sumy czasów. Testuje rzeczywisty mechanizm wątku z atrapami platformy i silnika. Panel BUG przeszedł 1024 kombinacje i 16384 profile kluczy. Macierz 512 × 3 × 120 nadal sprawdza opcje 1–9.
- Osobne poprawki `1505b8875`, `be16a9cd4` i `f5116cb5f` dotyczą zależności kompilacji i zmiany nazwy `isExile`. W Linuksie skompilowano 170 jednostek i zlinkowano testową DLL PE32 i386 z zasobami, Clang 19 i LLD 19, /Od bez LTO. Do oceny wydajności potrzebny jest zoptymalizowany build i uruchomienie Civ4.

### Integracja PF1–PF5 na x86

Bazą porównania jest `a2ef44208`, po scaleniu mastera i wdrożeniu Fluid. Przenieśliśmy wybrane mechanizmy z `performance-final` pod istniejące przełączniki, bez nowych kluczy INI i pól zapisu. Pozostaje jeden właściciel symulacji. Podczas rozliczenia Fluid jest nim wątek x86 w DLL. Nie ma nowego procesu, obliczeń na GPU ani równoległego planowania AI.

| Commit | Warunek | Zakres i unieważnianie |
|---|---|---|
| PF1 `5244792af` | 1 + 10 | [WorldPlotRefresh](../Sources/WorldPlotRefresh.h) przejmuje stan ograniczenia odświeżania przed zamknięciem okresu opcji 1. W trybie ciągłym workera łączy do 64 wpisów. Zapisuje ostatni kolor lub stan mgły i sumuje flagi odbudowy. Zachowuje kolejność warstw. Główny wątek opróżnia kolejkę po zapełnieniu, przed obserwującym wywołaniem, podglądem i publikacją. Logika odkrycia pól i zaniku widoczności pozostaje w symulacji. |
| PF2 `bb5129c24` | 2 i 4 działają niezależnie | [Indeks umów](../Sources/DiplomacyReuse.h) opcji 2 zachowuje kolejność ID z iteracji, pobiera żywą umowę na nowo i sprawdza strony. Część imperium opcji 4 filtruje technologie na podstawie wiedzy obu drużyn oraz zapisuje do 256 [decyzji handlowych](../Sources/TradeQuery.h) w jednym `AI_doDiplo`. Klucz uwzględnia kierunek, rodzaj pytania, parametry i uporządkowane listy. Pomijamy długie i nieobsługiwane oferty oraz obliczenia zmieniające stan SorenRand. Zmiany umów, technologii, pamięci i liczników kontaktu oraz wejście do dyplomacji unieważniają wyniki. |
| PF3 `7354058ac` | 8 | [PathQueryMemo](../Sources/PathQueryMemo.h) ogranicza powtórne wyliczanie obrony, stosunku sił i dopuszczalności przejścia dla jednej grupy w jednym `generatePath`. Osobne wyniki dla testu zagrożenia, pełne flagi, porównanie wskaźnika pola. Trafienie omija także liczenie sumy kontrolnej istniejącego cache pola. Dwa poziomy zagnieżdżenia zajmują razem około 64 KiB na x86. Głębsze wyszukiwania idą zwykłą ścieżką. |
| PF4 `afa8c0f9f` | 5 + 8 | [AttackCandidateMemo](../Sources/AttackCandidateMemo.h) współdzieli 32 wyniki między wstępnym filtrem z mastera i selektorem w obrębie jednego `AI_anyAttack`. Tylko widoczność, polityka ataku miast, minimalna liczba celów i możliwość wejścia grupy. Pozostają kolejność zbioru osiągalnego, próby zajęcia fortów, sprawdzenia długości drogi, szanse walki i obrona garnizonu. |
| PF5 `903fac4a5` | 7 + 8 | [TenderPathCache](../Sources/TenderPathCache.h) działa w `finalizeTenderContracts` dla AI przy aktywnych trzech składnikach opcji 7. Pamięta do 512 wyników, w tym brak drogi. Kluczem są pole startowe, cel, typ jednostki i limit drogi. Czyścimy przed `pushOrder`. Jednostka tymczasowa przechodzi cały cykl z `finishMoves`. Do innego pola pierwszy krok kosztuje co najmniej turę, więc maksymalna punktacja wynosi połowę wartości po uwzględnieniu produkcji. Lokalnie obowiązuje pełna wartość. Remis zachowuje wcześniejszego zwycięzcę. Odrzucenie ze względu na wynik nie zapisuje braku drogi. |

**Poprawka `0b7fd1a5a`.** W dodatkowym teście worker odczytał stary symbol, zanim główny wątek zdążył go wymienić. Opróżnienie kolejki dopiero przy wykonywaniu wywołania silnika było za późne, bo argument zawierał już skopiowany uchwyt. [Przed odczytem](../Sources/WorldPlotRefresh.inl) worker czeka teraz na oczekujące zmiany symboli. Test obejmuje także odczyt przed publikacją.

#### Jak interpretować wyniki PF

W tabeli porównujemy liczbę operacji w parach OFF i ON na tych samych danych. [Test Fluid](../Test/FluidEndTurn/test.py) korzysta z rzeczywistego mechanizmu przekazania pracy oraz atrapy silnika. [Testy PF2–PF5](../Test/PerformanceFinal/test.py) korzystają z nagłówków produkcyjnych i uproszczonych danych. Dla ataku i kontraktów pobierają też fragmenty metod bezpośrednio ze źródeł gry. Powtarzalność zapytań jest celowo duża.

| Próba | Przed | Po | Sprawdzenie |
|---|---:|---:|---|
| PF1, zapisy minimapy | 480 | 160 | Identyczne kolory. Liczba synchronicznych przejść z workera do wątku głównego spadła z 480 do 2 przed publikacją. Dodatkowo mgła, teren i symbole |
| PF2, wizyty w zbiorze umów | 31 744 | 2048 | Te same ID i kolejność po usunięciu i dodaniu umowy, także przy niezależnym przełączaniu opcji |
| PF2, powtarzane oceny handlu | 3968 | 248 | Zgodne wyniki. Osobno sprawdzono kolejność list, flagi, zmianę ziarna i unieważnianie |
| PF3, obrona, porównanie sił i ważność przejścia | 36 864 | 5120 | Te same odpowiedzi. Kolizje, zagnieżdżenie, zmiana grupy i przepełnienie licznika epoki |
| PF4, sprawdzenia widoczności | 2657 | 1920 | 256 układów, te same uporządkowane cele i liczba prób sprawdzenia drogi |
| PF5, wyszukiwania drogi dla ofert | 6400 | 3672 | 320 zleceń, ci sami zwycięzcy i punkty, 6400 cykli jednostki tymczasowej w obu próbach |

Przed wdrożeniem przeszło 26 zestawów `Test/*/test.py`, po nim 27. Po pominięciu czasów i dodatkowego wiersza PF1 wyjścia wszystkich 26 wspólnych zestawów były identyczne. Wyniki CSV PerformanceIntegration dla 384 przypadków bazowych, 51 rozszerzonych i 512 kombinacji opcji 1–9 × 3 scenariusze × 120 rund są bajtowo zgodne z bazą. Test sterowania BUG obejmuje 1024 konfiguracje i 16 384 profile kluczy. Opcję 10 sprawdza oddzielny test 120 cykli. Testy Fluid i PerformanceFinal przeszły również jako 32-bitowe programy i386 pod QEMU oraz w osobnym przebiegu ASan i UBSan z kontrolą wycieków.

Kontrolna kompilacja krzyżowa w Linuksie objęła 170 jednostek C++ DLL, Clang i LLD 23.1.8, Windows x86, SSE2, /O2 i Full LTO. Jednostki kompilowano osobno, bez generowania plików unity przez FASTBuild. Biblioteka Xerces pochodzi z osobnej kompilacji Clang 19. Sprawdzono format PE32 i386, flagę Large Address Aware i zasoby. Nazwy i numery porządkowe 1315 eksportów porównano z wcześniejszą DLL testową z Clang 19. Nie uruchamiano tej DLL w Civ4.

**Następny pomiar.** Dla samej integracji PF porównaj `a2ef44208` z `0b7fd1a5a` na tym samym Sunlight z opcjami 1–10 i identycznymi flagami kompilacji. Przełączanie 1 lub 10 zmienia również starsze mechanizmy. Do izolacji poszczególnych etapów użyj sąsiednich rewizji z tabeli, z poprawką uchwytów przy każdej próbie PF1. Sprawdź minimapę i symbole po podglądzie, anulowane umowy, stany RNG, cele ataków i zlecenia produkcji. Porównaj czas do podglądu i do pełnego sterowania. Liczby operacji z tabeli nie wystarczą do prognozy sekund na turę ani oceny siły AI.

### Kontrola tekstu i okien Fluid po PF1–PF5

Porównanie z archiwum `b957f3c5e` potwierdziło zgodność 17 funkcji `worldTurnText`, obsługi `getObjectText`, zmiany języka, przechwytywania okien gracza, EXE i Pythona oraz publikacji po jednym oknie. W `CvDLLButtonPopup.cpp` porównano 198 wywołań. Na gałęzi optymalizacji `gDLL->getText` korzysta z typowanych przeciążeń dla 0–16 argumentów. [Opis i testy](FluidEndTurn.md#tekst-i-kolejka-okien) wyjaśniają, dlaczego należy zachować tę drogę do oryginalnego interfejsu EXE.

- Poprawka `9b16962d7` dotyczy osobnego błędu. Przy włączonym `C2C_WORLD_WORKER_LOG` wymuszony brak pamięci przy zapisie licznika pozostawiał w kolejce wskaźnik na zwolniony obiekt wywołania Pythona. Teraz kolejka przejmuje własność przy wejściu, zwalnia obiekt po błędzie wstawienia i wyłącza liczniki po błędzie ich alokacji. Ten przypadek nie wyjaśnia historycznych awarii bez logowania.
- Zestaw `c32b95064` obejmuje dodatkowo rzeczywistą metodę alarmu oraz wygenerowany kod pośredniczący. Testy przeszły na hoście, na i386 pod QEMU i z ASan, UBSan oraz kontrolą wycieków. Używamy atrap EXE i obiektów Pythona. W grze warto sprawdzić serię okien po rozliczeniu, drugi koniec tury przy otwartym oknie i zamknięcie gry z oczekującym oknem.

## Co warto zrobić dalej

### 1. Zmierzyć pełną turę w grze

Najpierw porównaj 1–9 z 1–10 na tej samej DLL, przy identycznych warunkach i zapisie. [C2C_FLUID_TIMINGS](FluidEndTurn.md) mierzy od przyjęcia końca tury do publikacji, w tym gotowość planowania i pierwsze zlecenie podglądu. Rozdziel przetwarzanie świata i gospodarki, przygotowanie graczy, decyzje grup, szukanie tras, obsługę kontraktów, timery oraz czas poza DLL. Czas do pierwszej faktycznie wyświetlonej klatki trzeba sprawdzić w grze.

- [C2C_TURN_TIMINGS](PhasedTurns.md) wskazuje plik TSV dopisywany przez DLL. Użyj świeżych plików w osobnych procesach. Pomiar obejmuje czas między dezaktywacją gracza po automatyzacji a ostrzeżeniami przy następnej aktywacji. Pomija wcześniejsze automatyczne ruchy gracza i czas do pierwszej responsywnej klatki.
- Kolumna trybu i zmienna `C2C_PHASED_TURNS=0/1` dotyczą wyłącznie opcji 2. [compare.py](../Test/PhasedTurns/compare.py) oczekuje OFF w pierwszym pliku i ON w drugim. Porównanie dwóch wersji z włączoną opcją 2 wymaga osobnego zestawienia sparowanych czasów. Zapisz SHA, wersję Assets i konfigurację BUG obok logu.
- [UnitWork.log](../Sources/UnitWork.inl) pokazuje dziesięć najwolniejszych wpisów, próby tras, iteracje, odroczenia, zastoje i trafienia zasięgu. `C2C_REACH_VERIFY=1` porównuje trafienia z pełnym przeliczeniem i zwraca świeży wynik. Usuń tę zmienną do pomiaru czasu.
- **BUG → Logging → Profile Python calls** z włączonym logowaniem zapisuje `PythonTurns.log`. Czasy obejmują zagnieżdżone wywołania i część ludzką. Sumowanie wierszy może podwójnie policzyć tę samą pracę.
- Porównuj z tego samego zapisu przy stałym sprzęcie, kamerze, trybie okna, ustawieniach grafiki i Minimize AI Turn Slices. Zbierz co najmniej 121 wspólnych rund na wariant, odrzuć pierwszą przejściową i porównaj medianę oraz P95. Osobno sprawdź zwykłe zakończenie tury i autoplay. Powtarzaj krótsze próby z tego samego punktu, bo wojny i losowania mogą z czasem zmienić obciążenie.
- Sprawdzaj też skuteczność. Obserwuj braki garnizonów, bezczynnych robotników, czas oczekiwania na transport, powodzenie szturmów, rozwój i finanse AI. Sprawdź przejęcie miasta, wojnę, pokój, blokady, eliminację gracza, zapis i wczytanie w trakcie rundy.

### 2. Zweryfikować kolejność przygotowania obrony miast

**Obserwacja z kodu, bez wdrożenia i bez zmierzonego zysku.** W ścieżce `prepared` opcji 2 [CvPlayer::setTurnActive](../Sources/CvPlayer.cpp) dla kolejnych miast wywołuje `AI_preUnitTurn()` i `AI_doContractFloatingDefenders()`. Następnie `doTurnUnits()` przez [AI_doTurnUnitsPre](../Sources/CvPlayerAI.cpp) ponownie wywołuje `AI_preUnitTurn()` dla wszystkich miast i czyści cache zagrożenia pól.

[CvCityAI::AI_preUnitTurn](../Sources/CvCityAI.cpp) unieważnia liczbę potrzebnych obrońców, ocenę zagrożenia oraz listę najlepszych jednostek. `AI_getTotalAreaCityThreat()` może przy pierwszym zgłoszeniu odczytać także miasta jeszcze nieodświeżone. `AI_neededFloatingDefenders()` dodatkowo ma własny znacznik tury. Trzeba sprawdzić, czy wynik zależy od kolejności miast i czy przepada świeżo obliczona praca.

Proponowany eksperyment to porównanie z pełnym przeliczeniem przy odwróconej kolejności miast, po ruchu wroga i po zdobyciu miasta. Rozważyć wspólne unieważnienie przed pierwszą oceną, jeden przebieg liczący sumę i maksimum zagrożenia na obszar, potem zgłoszenia. Zachować aktualność po zmianach świata oraz priorytety i liczbę kontraktów.

### 3. Decyzje odłożone

- **Przebudowa kolejności faz lub rotacja cywilizacji na jednym wątku.** Obecne grupowanie już działa. Zmiana inicjatywy, wyników walk i kolejności RNG bez wykazanego zysku jest ryzykowna.
- **Sortowanie po polu zamiast ID w obrębie priorytetu.** Zyski przy wspólnym starcie są wyraźne w mikrotestach. Liczba rzeczywistych wyszukiwań i wpływ na pełną turę pozostają nieznane. Zmiana kolejności wpływa też na rezerwacje.
- **Jedna stała wycena końcowa i jeden wspólny wynik dla wszystkich właściwości, religii lub korporacji.** Miasta, role, siła źródła, warunki aktywacji i losowania mają znaczenie. Dzielimy składniki i geometrię, zachowując odrębne decyzje.
- **Całkowite pominięcie EXE.** Przeniesiono wybrane obliczenia do DLL. Najpierw zmierz liczbę i koszt powrotów do silnika, oczekiwania na misje oraz odbudów kolejki. Rozważaj większą przebudowę przy realnej szansie oszczędzenia np. 0,5–1 s na turze trwającej 9 s.

### 4. Przyszła wielowątkowość i sprzęt

Właściciel opisuje lokalny **PerformanceFinal**, proces roboczy x64 używany do zwierząt, barbarzyńców i spawnów oraz DX9On12 z mostkiem do VRAM po stronie x64. To informacje o środowisku lokalnym. Przed integracją sprawdź dostępność źródeł, format wymiany danych i zgodność rewizji. Nie zakładaj, że ta gałąź zawiera prywatny proces roboczy lub wykorzystuje GPU do decyzji AI.

Kierunek do zbadania po profilowaniu to rozdzielenie planowania i wykonania. DLL przygotowuje spójny stan do odczytu. Wątki robocze wyliczają propozycje na podstawie ID, profili i wersji zależności. Główny wątek rozstrzyga konflikty w określonej kolejności, sprawdza aktualność, rezerwuje cele i wykonuje misje. Unieważnione propozycje wracają do planowania. Obecne wersje sektorów są punktem wyjścia. Globalne cache, wskaźniki do obiektów gry, RNG, Python i interfejsy EXE wymagają osobnej oceny bezpieczeństwa wątkowego.

Pierwszymi kandydatami są praca robotników, logistyka, wsparcie i garnizony zaplecza. Kolejne ataki muszą uwzględniać wynik poprzednich starć. Sama odległość cywilizacji nie zapewnia niezależności ze względu na lotnictwo, porty, tunele, wspólną widoczność, umowy i zdarzenia globalne. GPU warto ocenić dla regularnych obliczeń masowych dopiero po uwzględnieniu kosztu transferu i synchronizacji. Nie wybrano jeszcze implementacji.
