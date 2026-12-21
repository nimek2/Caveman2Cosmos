# 10. Fluid End Turn

Opcję włącza się w **BUG → General → Misc → Fluid End Turn**. Domyślnie jest wyłączona. Przycisk **Enable All Performance Optimizations** włącza ją razem z opcjami 1–9. Używaj DLL i Assets z tej samej wersji. Klucz `FluidEndTurn` w sekcji Main ma ID 14. Stan kolejki podglądu istnieje tylko w pamięci.

## Kiedy można zacząć planować

1. [CvPlayer::changeEndTurn](../Sources/CvPlayer.cpp) przy przyjęciu końca tury człowieka odczytuje ustawienie i uruchamia zegar. Automatyczne ruchy gracza i ruchy kolejnych AI pozostają na dotychczasowej ścieżce. Opcja 1 ogranicza w tym czasie odświeżanie sceny.
2. Po ostatniej aktywacji [CvGame::doTurn](../Sources/CvGame.cpp) zamyka okres Limit Scene Redraw, żeby pokazać końcowe pozycje. Następnie udostępnia podgląd i przekazuje rozliczenie świata jednemu wątkowi w procesie x86. Wątek jest używany ponownie. Gdy opcja 2 działa, obejmuje to też [cztery fazy TurnBatch](../Sources/TurnBatch.inl) przy pierwszej aktywacji. Ruchy AI w kolejnej rundzie rozpoczynają się w zwykłej kolejności.
3. [WorldTurn](../Sources/WorldTurnRuntime.inl) oddaje wątkowi głównemu obsługę wywołań silnika i Pythona. Na czas wyświetlania podglądu symulacja czeka. Obsługiwane operacje myszy mogą pokazać m.in. zmiany kolejki miasta, obywateli i promocji. Podgląd jest tymczasowy. Skróty klawiaturowe i operacje wymagające gotowego świata mogą czekać do końca obliczeń.
4. Po rozliczeniu świata DLL sprawdza właściciela, wykonuje zebrane rozkazy w kolejności przyjęcia i zleca autozapis istniejącemu mechanizmowi. Okna dialogowe są udostępniane kolejno. Ponowny koniec tury czeka na ich obsłużenie. Zapis ręczny, wczytywanie i World Builder są blokowane podczas rozliczania.

Opcje 1 i 2 pozostają niezależne od 10. Pierwsza wersja Fluid obsługuje zwykłą grę jednoosobową na Ziemi, gdy człowiek jest pierwszym żywym graczem w kolejności aktywacji. Wymaga działającego okna gry. Inicjalizacja dodatkowej mapy, aktywna dyplomacja, pauza, automatyczna rozgrywka, tury równoczesne, Advanced Start, World Builder i zakończenie gry wykluczają tę ścieżkę. Gdy nie można zainicjalizować obsługi okna lub uruchomić wątku, rozliczenie pozostaje synchroniczne. Po rozpoczęciu zmian świata nie wolno powtarzać tej samej rundy po błędzie.

### Odświeżanie pól z opcją 1

Przy aktywnym Limit Scene Redraw w chwili przekazania świata do workera [PF1](../Sources/WorldPlotRefresh.h) grupuje do 64 zapisów obrazu. Łączy powtórzenia w jednej warstwie, w tym kolor minimapy, końcowy stan mgły i żądania odświeżenia symboli. Główny wątek wykonuje je przed podglądem, obserwującym wywołaniem silnika lub publikacją. Gdy worker potrzebuje uchwytu symbolu, czeka na jego odświeżenie przed odczytem. Wyłączenie opcji 1 pozostawia możliwość planowania w opcji 10.

## Jak zmierzyć efekt na Sunlight

W wierszu polecenia Windows ustaw ścieżkę do pliku w istniejącym, zapisywalnym katalogu. Uruchom grę z tego samego okna. Najpierw włącz 1–9 i wyłącz 10. W drugim przebiegu użyj nowego pliku i włącz też 10.

```bat
set "C2C_FLUID_TIMINGS=%TEMP%\sunlight-off.tsv"
```

Zmienna jest opcjonalna. Plik TSV zawiera jeden wiersz na zakończony pomiar. `turn` oznacza numer przyjętej tury, `phased` stan opcji 2 w rozliczanej rundzie, a `fluid` uruchomienie wątku z podglądem. Przy `fluid=0` i zaznaczonej opcji sprawdź warunki powyżej. Wszystkie czasy to milisekundy zegarowe.

| Pole | Znaczenie |
|---|---|
| `planning_ms` | Od przyjęcia końca tury do gotowości przyjmowania wejścia po starcie wątku. −1 przy zwykłej turze. |
| `first_preview_ms` | Od tego samego początku do pierwszego zlecenia odrysowania podglądu po interakcji. −1, jeśli go nie było. Faktyczne wyświetlenie klatki przez EXE następuje później. |
| `total_ms` | Do zakończenia rozliczenia, publikacji rozkazów i zlecenia autozapisu. Oczekiwanie na zamknięcie kolejnych okien i asynchroniczny zapis na dysku mogą trwać dłużej. |
| `moves_ms` | Ruchy automatyczne człowieka, tury AI i przygotowanie przekazania świata. |
| `routes_ms`, `deals_ms`, `teams_ms` | Zaległe szlaki, początek rozliczenia z umowami, zespoły. |
| `properties_ms`, `maps_ms`, `spawns_ms`, `world_ms` | Property Solver, mapy, barbarzyńcy i spawny, pozostałe operacje świata do rozpoczęcia aktywacji. |
| `activation_ms`, `units_ms` | Aktywacja poza wydzielonymi fazami oraz od wejścia w obsługę jednostek aktywnego gracza do końca aktywacji. |
| `economy_ms`, `policy_ms`, `diplomacy_ms`, `finalize_ms` | Sumy dla wszystkich uczestników poszczególnych faz opcji 2. Bez TurnBatch odpowiednie czynności są częścią zwykłej aktywacji. |
| `tail_ms`, `publish_ms` | Końcowe reguły, zwycięstwo i aktualizacje silnika, następnie publikacja i zlecenie autozapisu. |

Od `moves_ms` do `publish_ms` czasy sumują się do `total_ms` z dokładnością zaokrągleń. Zawierają oczekiwanie na silnik i obsługę podglądu w danej fazie. Dwa znaczniki gotowości są punktami na tej osi czasu. Starszy `C2C_TURN_TIMINGS` ma inne granice pomiaru.

Porównuj ten sam zapis, tę samą DLL i pozostałe ustawienia. Zrób serię bez interakcji i osobną z identyczną próbą zaznaczenia jednostki. Raportuj medianę i 95. percentyl. Dla każdej pary porównaj `total_ms` OFF z `planning_ms` ON oraz osobno oba `total_ms`. Różnica między gotowością a końcem obliczeń to dostępne okno planowania. Miarą faktycznej reakcji jest czas do widocznego efektu na ekranie. Sprawdź też zgodność stanu miast, jednostek i RNG bez rozkazów oraz po wydaniu tych samych rozkazów po publikacji. Przetestuj wczytanie autozapisu i zamknięcie gry.

## Tekst i kolejka okien

Wywołuj `gDLL->getText` przez [typowane przeciążenia](../Sources/WorldTurnText.h). Przy wywołaniu z workera argumenty pozostają na jego stosie do zakończenia synchronicznej pracy wątku głównego. Dopiero ten wątek wywołuje `getTextRaw` na oryginalnym interfejsie silnika. Fasada nie może odtworzyć typów ze zmiennej liczby argumentów. Nie wolno przekazywać do niej surowego wywołania ani odraczać pobrania tekstu do chwili publikacji okna.

[Próba tekstu i okien](../Test/FluidEndTurn/popupText.h) sprawdza wywołania z 0–16 argumentami, promocje typów C, tymczasowy napis, błąd zwrócony przez silnik, odświeżenie tekstu po zmianie języka i kolejność okien z alarmem. [Próba przejęcia obiektu Pythona](../Test/FluidEndTurn/popupCapture.h) wymusza brak pamięci w kolejce i statystykach. `queuePopup` przejmuje obiekt także przy błędzie wstawienia. Po wywołaniu tej funkcji kod zgłaszający okno nie może zwolnić obiektu samodzielnie.

## Diagnostyka i testy

Dodatkowy `C2C_WORLD_WORKER_LOG` przyjmuje ścieżkę pliku i włącza kosztowne liczniki wywołań, wejścia i kolejek. Do porównań czasu pozostaw go wyłączonego. Usuń wcześniejsze zmienne diagnostyczne PerformanceFinal, szczególnie `C2C_WORLD_WORKER` (0 wyłącza, 1 wymusza żądanie, 2 uruchamia próbę synchroniczną) i `C2C_WORLD_CONTINUOUS`.

- `python3 -B Test/FluidEndTurn/test.py` uruchamia kod wątku i kolejki z dwoma wątkami oraz atrapami Win32, GIL, graczy i silnika. Wymaga kompilatora C++17.
- [Testy konfiguracji](../Test/PerformanceIntegration/README.md) oddzielają ustawienia panelu od macierzy symulacji.
- [Generator](../Tools/GenerateWorldTurnBridge.py) odtwarza mostek z nagłówków DLL. Po zmianie interfejsów uruchom `python3 -B Tools/GenerateWorldTurnBridge.py` i sprawdź różnice w kodzie oraz manifeście. Źródłem mechanizmu jest [PerformanceFinal](https://github.com/nimek2/Caveman2Cosmos/tree/b957f3c5eb95b0461395869bc08cce9403038344).

Testy syntetyczne nie sprawdzają rzeczywistej obsługi okna Civ4, interpretera Python 2.4 ani zgodności rozgrywki na Sunlight. Do czasu testów w grze opcję traktujemy jako eksperymentalną.
