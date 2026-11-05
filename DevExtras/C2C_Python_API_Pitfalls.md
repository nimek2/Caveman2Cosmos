# C2C: niedostĂ„â„˘pne metody i puÄąâ€šapki API Pythona

## Strategic Rivers fixture Ă˘â‚¬â€ť confirmed 2026-11-02

- `CyCamera().JustLookAtPlot(CyPlot)` raised `RuntimeError: unidentifiable
  C++ exception` in the copied-save river fixture. With viewports disabled,
  `CyCamera().JustLookAt(plot.getPoint())` successfully centered all three
  scenes. Evidence: `Build/StrategicRivers_2026-11-02/codex-fixture-08` and
  its actual game screenshots. Do not infer EXE camera signatures from SDK
  method names alone.
- `CyMap.bringIntoView` takes seven arguments in this branch:
  `(x, y, lookAt, forceCenter, displayCityScreen, selectCity, addSelectedCity)`.
  Its binding docstring incorrectly mentions three. Check `CyMap.h/.cpp`.
  Do not force a viewport rebuild merely to move a camera when viewports are
  disabled: the synthetic city fixture crashed in `CvMap::afterSwitch` /
  `CvCity::setupGraphical` / `CvPlot::getBonusType`. This is evidence for that
  fixture, not a claim that every normal viewport switch fails.
- `CyCity.changeHasBuilding(type, bool)` is exported; adding a gate building
  does not immediately publish the city's settled economy/gate snapshot.
  The full diagnostic recalculation published it. A presence check and
  `getTradeNetworkGateTier` can therefore temporarily disagree in a fixture.
- `CyCity.setCulture(owner, amount, updatePlots)` takes three arguments.
  Worker plot eligibility requires city cultural influence, not ownership
  alone. The river fixture uses a temporary inland support city to satisfy
  the ordinary rule; it does not relax production placement rules.
- Extraction specializations can share the additional slots. Calling
  `setImprovementType(MINE)` on a farm may add a compatible mining
  specialization while keeping the farm primary. To test a standalone mine
  as the primary, clear the primary first; use `hasImprovement` when testing
  coexistence rather than assuming every addition replaces the primary.
- Two queued human movement missions need not both execute within one Python
  `gameUpdate` callback: native mission/animation state can keep the second
  command pending. The canal-removal fixture issues its second move on a later
  update and checks the resulting position, bank, remaining moves and queue.
  Fixture-10 confirmed `(47,8,100,5,0)` before removal transfer and
  `(48,8,0,4,1)` afterwards. Do not mistake a pending second mission for a
  failed path or assume Python callbacks advance animation while running.

## Worker build checks Ă˘â‚¬â€ť confirmed 2026-11-02

- `CyUnit.canBuild(...)` is not exported on routeRev. The copied-save military
  fixture confirmed `AttributeError`; do not infer it from `CvUnit::canBuild`.
- `CyPlot.canBuild(buildID, ownerID, testVisible)` checks plot eligibility.
  Action technology can be checked with `CvBuildInfo.getTechPrereq()` and
  `CyTeam.isHasTech(techID)`. A unit type's permission is
  `buildID in [info.getBuild(i) for i in xrange(info.getNumBuilds())]`;
  see the active `CyInfoInterface1.cpp` exports. `hasBuild` takes a typed
  `BuildTypes` enum and rejects a plain integer from `getInfoTypeForString`
  (confirmed by game-07 `ArgumentError`). `getBuilds(buildID)` is absent.
  These component checks do not replace all live `CvUnit::canBuild` rules;
  use the native predicate or actual worker action for full unit legality.
- This C2C branch counts unit types directly: `CyPlayer.getUnitCount(unitID)`
  and `getUnitCountPlusMaking(unitID)` replace assumptions about Civ4 unit
  classes. `getUnitClassCount` and `CvUnitInfo.getUnitClassType` are absent
  from the current bindings. The corrected game fixture records actual type
  counts in `game-09/state.tsv` and `game-12/state.tsv`.
- Evidence: `Build/MilitaryWorkshops_2026-11-01/game-06/PythonErr.log` and
  current `CyUnit.h`, `CyPlot.cpp`, `CvPythonUnitLoader.cpp`,
  `CyInfoInterface1.cpp` and `CyInfoInterface2.cpp`.

Zapisane na proÄąâ€şbĂ„â„˘ uÄąÄ˝ytkownika 2026-10-26 po powtÄ‚Ĺ‚rnym bÄąâ€šĂ„â„˘dzie
`CyCity.isNone()`. To jest trwaÄąâ€ša lista ustaleÄąâ€ž dla kolejnych zadaÄąâ€ž.
Dotyczy Pythona uruchamianego przez grĂ„â„˘; narzĂ„â„˘dzia poza grĂ„â€¦ mogĂ„â€¦ uÄąÄ˝ywaĂ„â€ˇ Python 3.

## Potwierdzone bÄąâ€šĂ„â„˘dy Ă˘â‚¬â€ť nie powtarzaĂ„â€ˇ

| Nie uÄąÄ˝ywaĂ„â€ˇ / nie zakÄąâ€šadaĂ„â€ˇ | WÄąâ€šaÄąâ€şciwe podejÄąâ€şcie w obecnym C2C | Potwierdzenie |
| --- | --- | --- |
| `city.isNone()` | SprawdzaĂ„â€ˇ `city is None` / `city is not None`, gdy dane API zwraca brak miasta jako `None`. | `Sources/CvPythonCityLoader.cpp` nie eksportuje `isNone`. Ten bÄąâ€šĂ„â€¦d zatrzymaÄąâ€š test ConstructionStock oraz wyÄąâ€šĂ„â€¦czyÄąâ€š rysowanie Extra Yields. |
| `plot.isNone()`, `unit.isNone()`, `group.isNone()` jako uniwersalna kontrola wrapperÄ‚Ĺ‚w | SprawdziĂ„â€ˇ konkretnĂ„â€¦ funkcjĂ„â„˘ zwracajĂ„â€¦cĂ„â€¦ obiekt i sposÄ‚Ĺ‚b reprezentowania braku obiektu. Nie dopisywaĂ„â€ˇ `isNone()` z pamiĂ„â„˘ci o vanilla Civ4 lub innym modzie. | Obecne bindingi `CyPlot`, `CyUnit`, `CySelectionGroup` nie eksportujĂ„â€¦ tej metody. |
| `city.getNumCityPlots()` | `city.getWorkablePlotCount()`, nastĂ„â„˘pnie `city.getCityIndexPlot(i)`. | `Sources/CvPythonCityLoader.cpp`; `Sources/CyCity.cpp`: wrapper `getWorkablePlotCount` wywoÄąâ€šuje C++ `getNumCityPlots`. Nazwy C++ i Python sĂ„â€¦ rÄ‚Ĺ‚ÄąÄ˝ne. |
| `city.isWorkingPlot(iIndex)` | `city.isWorkingPlot(plot)` Ă˘â‚¬â€ť przekazaĂ„â€ˇ `CyPlot`. | `Sources/CyCity.h` i `.cpp`: `bool isWorkingPlot(const CyPlot& kPlot) const`. Docstring bindingu w `CvPythonCityLoader.cpp` bÄąâ€šĂ„â„˘dnie mÄ‚Ĺ‚wi o indeksie. |
| ZakÄąâ€šadaĂ„â€ˇ, ÄąÄ˝e kaÄąÄ˝dy element enuma C++ istnieje jako `UnitAITypes.NAZWA` w Pythonie | SprawdziĂ„â€ˇ rejestracjĂ„â„˘. Dla nazw rejestrowanych w infos uÄąÄ˝ywaĂ„â€ˇ `gc.getInfoTypeForString("NAZWA")` i obsÄąâ€šuÄąÄ˝yĂ„â€ˇ wynik `-1`. | WczeÄąâ€şniejszy hook pomiarowy zatrzymaÄąâ€š siĂ„â„˘ na nieudostĂ„â„˘pnionych enumach; poprawka i ÄąĹźrÄ‚Ĺ‚dÄąâ€ša opisane w `DevExtras/SpecialAndSupportUnits_2026-10-22.txt`. |

Nie jest to zakaz `isNone()` na wszystkich klasach. Obecnie metoda jest
eksportowana dla `CyDeal` oraz `CyReplayInfo`. Nie przenosiĂ„â€ˇ tego zaÄąâ€šoÄąÄ˝enia
na `CyCity` ani inne wrappery. Samo `obj is not None` takÄąÄ˝e nie dowodzi, ÄąÄ˝e
kaÄąÄ˝dy moÄąÄ˝liwy wrapper ma poprawny wewnĂ„â„˘trzny wskaÄąĹźnik; sprawdziĂ„â€ˇ miejsce
tworzenia i zwracania danego obiektu.

PrzykÄąâ€šad poprawnego wywoÄąâ€šania API miasta:

```python
if city is not None:
    for i in xrange(city.getWorkablePlotCount()):
        plot = city.getCityIndexPlot(i)
        if plot is not None:
            worked = city.isWorkingPlot(plot)
```

## Gdzie sprawdzaĂ„â€ˇ API przed uÄąÄ˝yciem

1. ZnaleÄąĹźĂ„â€ˇ `.def("nazwa", ...)` w bindingach **bieÄąÄ˝Ă„â€¦cego brancha**.
2. SprawdziĂ„â€ˇ podpis i implementacjĂ„â„˘ wrappera `Cy*` w `.h` i `.cpp`.
   Sam docstring nie wystarcza; `isWorkingPlot` jest potwierdzonym przykÄąâ€šadem.
3. SprawdziĂ„â€ˇ typ argumentu, zwracany obiekt, obsÄąâ€šugĂ„â„˘ `None` / `-1` i politykĂ„â„˘
   zwracania obiektÄ‚Ĺ‚w. Istnienie metody w `CvCity` nie oznacza eksportu w `CyCity`.
4. Przy nowej metodzie DLL dostarczyĂ„â€ˇ pasujĂ„â€¦cĂ„â€¦ DLL; nowy skrypt z wczeÄąâ€şniejszĂ„â€¦
   DLL moÄąÄ˝e nie mieĂ„â€ˇ danego API. Paczka musi mieĂ„â€ˇ spÄ‚Ĺ‚jne zaleÄąÄ˝noÄąâ€şci Pythona.

| Obiekt | Bindingi / implementacja |
| --- | --- |
| Miasto | `Sources/CvPythonCityLoader.cpp`, `Sources/CyCity.h`, `Sources/CyCity.cpp` |
| Pole | `Sources/CvPythonPlotLoader.cpp`, `Sources/CyPlot.h`, `Sources/CyPlot.cpp` |
| Jednostka | `Sources/CvPythonUnitLoader.cpp`, `Sources/CyUnit.h`, `Sources/CyUnit.cpp` |
| Gra | `Sources/CyGameInterface.cpp`, `Sources/CyGame.h`, `Sources/CyGame.cpp` |
| Informacje XML | `Sources/CyInfoInterface*.cpp` oraz odpowiednie wrappery / klasy infos |
| Enumy | `Sources/CyEnumsInterface.cpp`; dynamiczne rejestracje takÄąÄ˝e w `Sources/CvGlobals.cpp` |

Nie wymyÄąâ€şlaĂ„â€ˇ metod ekranowych, kamery ani silnika. CzĂ„â„˘Äąâ€şĂ„â€ˇ API pochodzi
z zamkniĂ„â„˘tego EXE, a nie z DLL moda. JeÄąâ€şli nie ma go w ÄąĹźrÄ‚Ĺ‚dÄąâ€šach SDK,
szukaĂ„â€ˇ potwierdzonego uÄąÄ˝ycia w projekcie lub sprawdziĂ„â€ˇ rzeczywiste API
w runtime. Dokumentacja innego moda nie jest dowodem zgodnoÄąâ€şci z C2C.

## DuÄąÄ˝e wartoÄąâ€şci kultury Ă˘â‚¬â€ť potwierdzenie 2026-10-28

- `CyCity.calculateCulturePercent(player)` nie jest wiarygodne przy duÄąÄ˝ej
  zgromadzonej kulturze. Obecne `CvCity::calculateCulturePercent` mnoÄąÄ˝y
  `getCultureTimes100(player) * 100` jako 32-bitowy `int` przed dzieleniem.
  W odczycie Snofru wynik rÄ‚Ĺ‚ÄąÄ˝niÄąâ€š siĂ„â„˘ od ilorazu surowych wartoÄąâ€şci w 26/73
  miastach, a w duÄąÄ˝ym zapisie w 121/125. PrzykÄąâ€šad stolicy Snofru:
  wÄąâ€šasna kultura i suma po 212992000 (times100), lecz metoda zwraca 0
  zamiast 100. To bÄąâ€šĂ„â€¦d arytmetyki, nie brak eksportu metody.
- Dla udziaÄąâ€šu kultury zgromadzonej w mieÄąâ€şcie odczytaĂ„â€ˇ
  `city.getCultureTimes100(player)` i `city.countTotalCultureTimes100()`,
  po czym obliczyĂ„â€ˇ iloraz w Pythonie z szerokĂ„â€¦ arytmetykĂ„â€¦ (np. mnoÄąÄ˝nik
  `100L` w Pythonie 2.4) albo w C++ z typem 64-bitowym. ObsÄąâ€šuÄąÄ˝yĂ„â€ˇ sumĂ„â„˘ 0.
  Przy sumach przekraczajĂ„â€¦cych zakres int trzeba rÄ‚Ĺ‚wnieÄąÄ˝ zweryfikowaĂ„â€ˇ
  sam getter sumy, zamiast zakÄąâ€šadaĂ„â€ˇ brak kolejnego przepeÄąâ€šnienia.
- Nie myliĂ„â€ˇ tego z narodowoÄąâ€şciĂ„â€¦ na polu miasta:
  `city.plot().calculateCulturePercent(player)` operuje na innym zasobie
  kultury. Do nowego wskaÄąĹźnika integralnoÄąâ€şci uÄąÄ˝yto ilorazu
  `plot.getCulture(player) / plot.countTotalCulture()`; we wszystkich
  289 zbadanych miastach odpowiadaÄąâ€š on procentowi z pola. Nie zastĂ„â„˘powaĂ„â€ˇ
  jednego zasobu drugim tylko w celu obejÄąâ€şcia przepeÄąâ€šnienia.
- Dowody i surowe dane: `Build/CulturalIntegrity_2026-10-28/analysis.json`,
  `*/recalculated-cities.tsv`; bindingi i wrappery w `CvPythonCityLoader.cpp`,
  `CyCity.cpp`, implementacja w `CvCity.cpp`.

## Python 2.4 i testy

- `CyPlot.isPeak()` wywoÄąâ€šuje **`CvPlot::isAsPeak()`**, nie `isPeak()`.
  UwzglĂ„â„˘dnia rÄ‚Ĺ‚wnieÄąÄ˝ cechy z `bCountsAsPeak`, np. uÄąâ€şpiony wulkan.
  Fizyczny szczyt moÄąÄ˝na rozpoznaĂ„â€ˇ przez
  `plot.getPlotType() == PlotTypes.PLOT_PEAK`. XML `Is/TAG_PEAK` sprawdza
  fizyczny szczyt; aby odwzorowaĂ„â€ˇ odczyt `CyPlot.isPeak()` w warunku XML,
  naleÄąÄ˝y uwzglĂ„â„˘dniĂ„â€ˇ rÄ‚Ĺ‚wnieÄąÄ˝ odpowiednie cechy. Potwierdzenie:
  `Sources/CyPlot.cpp`, `Sources/CvGameObject.cpp` i test Native Promotions
  dla Tokio w zapisie Codex (2026-10-30).

- Gra uÄąÄ˝ywa **Python 2.4**, nie 2.7 ani 3. Nie uÄąÄ˝ywaĂ„â€ˇ m.in. f-stringÄ‚Ĺ‚w,
  `with`, `a if warunek else b`, `except E as e`, `.format()`, set/dict
  comprehensions ani builtinÄ‚Ĺ‚w `any()` / `all()` bez zapewnionej implementacji.
  Nie zakÄąâ€šadaĂ„â€ˇ obsÄąâ€šugi `max(..., key=...)` / `min(..., key=...)` z nowszych wersji.
- Parsowanie w Pythonie 3 nie jest testem zgodnoÄąâ€şci z grĂ„â€¦. WeryfikowaĂ„â€ˇ parserem
  Python 2.4 i wykonywaĂ„â€ˇ zmienionĂ„â€¦ Äąâ€şcieÄąÄ˝kĂ„â„˘, nie tylko import moduÄąâ€šu.
- Mocki majĂ„â€¦ udostĂ„â„˘pniaĂ„â€ˇ wyÄąâ€šĂ„â€¦cznie prawdziwe metody i wÄąâ€šaÄąâ€şciwe sygnatury.
  Nie dodawaĂ„â€ˇ fikcyjnego `isNone()` do mocka, aby test przechodziÄąâ€š.
  Audyt nazw bindingÄ‚Ĺ‚w nie zastĂ„â„˘puje sprawdzenia sygnatur i zachowania.
- SprawdzaĂ„â€ˇ importy i inicjalizacjĂ„â„˘ z **gotowej paczki ZIP na docelowej bazie**.
  Brak `ShipyardUI` w poprzedniej paczce Extra Yields wyÄąâ€šĂ„â€¦czyÄąâ€š caÄąâ€šy interfejs.
- BÄąâ€šĂ„â€¦d opcjonalnej nakÄąâ€šadki powinien zostawiĂ„â€ˇ dziaÄąâ€šajĂ„â€¦cy interfejs i zapisaĂ„â€ˇ
  traceback. Fallback nie jest dowodem dziaÄąâ€šania nowej funkcji: test musi
  potwierdziĂ„â€ˇ, ÄąÄ˝e wÄąâ€šaÄąâ€şciwa Äąâ€şcieÄąÄ˝ka faktycznie narysowaÄąâ€ša elementy.
- Testy wewnĂ„â„˘trzne nie potwierdzajĂ„â€¦ poprawnego wyglĂ„â€¦du w silniku gry.
  Nie uruchamiaĂ„â€ˇ gry, gdy uÄąÄ˝ytkownik zleciÄąâ€š tylko testy wewnĂ„â„˘trzne.

## ÄąĹˇlady powtÄ‚Ĺ‚rzonych usterek

- `DevExtras/ConstructionStock_2026-10-14.md`: wczeÄąâ€şniejszy test przerwany
  przez nieobsÄąâ€šugiwane `CyCity.isNone()`.
- Extra Yields, 2026-10-26: `AttributeError: 'CyCity' object has no attribute
  'isNone'`; nakÄąâ€šadka przywracaÄąâ€ša stare yieldy, mimo ÄąÄ˝e gÄąâ€šÄ‚Ĺ‚wny interfejs dziaÄąâ€šaÄąâ€š.
  Poprawka na branchu `codex/extra-yields`, commit
  `65daaa04f0237fc3f121ca1fba0d550d1762f2d8`, obejmuje Äąâ€şcisÄąâ€šy mock miasta
  i `Test/ExtraYieldsApiReview.py` sprawdzajĂ„â€¦cy uÄąÄ˝yte nazwy metod wzglĂ„â„˘dem bindingÄ‚Ĺ‚w.

Po kolejnym potwierdzonym bÄąâ€šĂ„â„˘dzie API dopisaĂ„â€ˇ tu: bÄąâ€šĂ„â„˘dne wywoÄąâ€šanie, poprawny
odpowiednik oraz plik bindingu / wrappera. Nie wpisywaĂ„â€ˇ przypuszczeÄąâ€ž jako zakazÄ‚Ĺ‚w.

## BUG event manager Ă˘â‚¬â€ť confirmed 2026-10-30

- `BugEventManager.getEventManager()` does not exist. Use
  `CvEventInterface.getEventManager()`, as the current BUG configuration handlers
  do in `Assets/Python/BUG/BugConfig.py`. Confirmed by the tactical-promotions
  Codex fixture (`Build/TacticalPromotions_2026-10-30/codex-02`) and by
  `Assets/Python/EntryPoints/CvEventInterface.py`. This is for the temporary
  diagnostic event collector; feature modules should normally register events
  through their BUG XML configuration.
- DLL `CvEventReporter::genericEvent` callbacks receive their payload as
  `argsList[0][0]`, not as a flat `argsList`. Verified in the tactical Codex
  fixture (`codex-03`), `Sources/CvDLLPythonEvents.cpp::reportGenericEvent`,
  and the existing `CvEventManager.onCombatLogCalc` handler. Test doubles must
  preserve this nesting when invoking a generic-event callback.

## Okna i lokalizacja Ă˘â‚¬â€ť potwierdzenie Cultural Integrity, 2026-10-28

- `CyPopup.setHeaderString(text)` nie dziaÄąâ€ša: metoda wymaga takÄąÄ˝e argumentu
  wyrÄ‚Ĺ‚wnania, np. `popup.setHeaderString(text, 1 << 2)`. Potwierdzono wyjĂ„â€¦tkiem
  `ArgumentError` w prawdziwej grze; zgodne przykÄąâ€šady sĂ„â€¦ w `CvEventManager.py`
  i `Contrib/autologEventManager.py`. `setBodyString` rÄ‚Ĺ‚wnieÄąÄ˝ otrzymuje tekst
  i wyrÄ‚Ĺ‚wnanie. Nie zakÄąâ€šadaĂ„â€ˇ wartoÄąâ€şci domyÄąâ€şlnych z innej wersji Civ4.
- Nie mieszaĂ„â€ˇ placeholderÄ‚Ĺ‚w Pythona (`%s`, `%.2f`, `%%`) z pÄ‚Ĺ‚ÄąĹźniejszym
  formatowaniem wyniku `CyTranslator().getText`: translator silnika moÄąÄ˝e juÄąÄ˝
  przetworzyĂ„â€ˇ procenty. W Cultural Integrity spowodowaÄąâ€šo to `ValueError:
  incomplete format`. StosowaĂ„â€ˇ natywne placeholdery Civ4 (`%s1`, `%s2`, itd.)
  i przekazywaĂ„â€ˇ argumenty do `getText`; liczby dziesiĂ„â„˘tne moÄąÄ˝na wczeÄąâ€şniej
  zamieniĂ„â€ˇ na sformatowane ciĂ„â€¦gi. Potwierdzone dziaÄąâ€šajĂ„â€¦cym odczytem wszystkich
  tooltipÄ‚Ĺ‚w miast i paÄąâ€žstw w zapisie Codex.
- Dowody: `Build/CulturalIntegrityImplementation_2026-10-28/codex-01` i
  `codex-03`; regresja sygnatur w `Test/CulturalIntegrityRegression.py`.

## Python 2.4: try/except/finally Ă˘â‚¬â€ť potwierdzenie 2026-10-29

- Jedna instrukcja `try` z jednoczesnym `except` i `finally` nie jest poprawna
  w Pythonie 2.4 (poÄąâ€šĂ„â€¦czona skÄąâ€šadnia pojawiÄąâ€ša siĂ„â„˘ pÄ‚Ĺ‚ÄąĹźniej). UÄąÄ˝yĂ„â€ˇ zewnĂ„â„˘trznego
  `try/finally` i wewnĂ„â„˘trznego `try/except` albo osobnego resetowania stanu
  na Äąâ€şcieÄąÄ˝ce sukcesu i w obsÄąâ€šudze wyjĂ„â€¦tku. Potwierdzone parserem gry w
  `Build/CulturalIntegrityOptional_2026-10-29/InGame.py`; poprawiony skrypt
  ponownie zweryfikowano rzeczywistym `ValidatePython24.exe`.

## Carrier benchmark API checks Ă˘â‚¬â€ť 2026-10-30

- `CyTeam.isAtWar(argument)` takes `bCountMinors`, not another team's ID.
  For a specific opponent use `team.isAtWarWith(otherTeamID)`. Confirmed in
  `Sources/CyTeam.h`, `CyTeam.cpp` and `CyTeamInterface.cpp` on routeRev and
  local master `bcf1d3c58`. Passing a team ID can silently become a boolean.
- `CyPlot.isAdjacentToLand()` is not exported by the current plot bindings,
  although the C++ method exists. Scenario setup can inspect neighboring
  plots with `CyMap.plot(x, y).isWater()`, respecting bounds/wrapping. The
  carrier fixture uses bounded interior neighbors; it does not require an
  unexported convenience method.
- C++ `CvUnit::isHuman()` uses the owner's `isHumanPlayer()` flag. Human
  autoplay is therefore not a valid fixture for caches that explicitly
  exclude human units. Select and verify a living nonhuman, non-NPC owner.
  This was confirmed by the discarded human-carrier control and by
  `Sources/CvUnit.cpp`, `CyPlayer.cpp` and `CvPythonPlayerLoader.cpp`.

## Active enum registration - confirmed 2026-10-31

- An enum export in `Sources/CyEnumsInterface.cpp` alone does not prove that
  it exists in the game. `Sources/CvDLLPython.cpp` invokes
  `CvPythonEnumLoader::CyEnumsPythonInterface()` from
  `Sources/CvPythonEnumLoader.cpp`. Register new constants in that active
  loader and test the bootstrap call as well as the export.
- The first Military Doctrines benchmark found that the missing active export
  of `GameOptionTypes.GAMEOPTION_COMBAT_MILITARY_DOCTRINES` prevented
  `DoctrineOptions` from completing import. BUG then reported missing
  `onChanged`/`onLoad` and a missing `RoMOptionsTab` class. Correct replacement:
  add the `.value(...)` registration to `CvPythonEnumLoader.cpp`, retaining
  compatibility with the legacy file. Evidence: rejected run
  `Build/MilitaryDoctrinesBenchmark_2026-10-31/off-1/PythonErr.log` and the
  production bootstrap. The former regression checked only the legacy file.

## Terrain IDs in in-game fixtures Ă˘â‚¬â€ť confirmed 2026-11-02

- The current C2C XML uses `TERRAIN_GRASSLAND`, not `TERRAIN_GRASS`.
  Check `gc.getInfoTypeForString(...) >= 0` before passing XML IDs to setters.
  Passing the missing name's `-1` to `CyPlot.setTerrainType` made a synthetic
  island crash the next property-solver turn in `CvGameObjectPlot::foreachManipulator`.
  Evidence: `Build/CivilianRefinement_2026-11-02/fixture-pickup-02` and
  `crash-stack.txt`; the corrected fixture completed in `fixture-pickup-03`.
- Normalize coordinates before `CyPlayer.initUnit`, even when `CyMap.plot`
  successfully resolves a coordinate across a wrapped map edge. The plot
  lookup does not make the original out-of-range integers valid for unit
  creation. The transport fixture hit the native "Unit with NULL group ID"
  dialog and a C++ exception; `(x + offset) % world.getGridWidth()` fixed the
  same scenario (`fixture-loss-05`). Keep bounded coordinates on nonwrapping maps.
- `UnitAITypes.UNITAI_INFILTRATOR` is not registered in the current active
  Python enum loader. For an XML unit's default role, use the exported
  `gc.getUnitInfo(unitType).getDefaultUnitAIType()` rather than inventing or
  copying an enum number. Confirmed in `CyInfoInterface1.cpp` and
  `Build/CivilianRefinement_2026-11-02/fixture-warm-01`.

## Ocean canal fixture â€” confirmed 2026-11-03

- `CyUnit.doCommand(CommandTypes, data1, data2)` is available.
  `canDoCommand` was absent; this implementation deliberately adds its native
  read-only wrapper `(CommandTypes, data1, data2, testVisible)`. Do not infer
  its presence on an older DLL.
- The existing diagnostic-only `testResourceAccessCopies` originally changed
  the city cache/local economy but did not populate the settlement material
  ledger used by port construction. The ocean fixture identified disabled
  International Ports with zero site materials despite city cache copies.
  The diagnostic API now calls the real `allocateLocal` ledger function, then
  rechecks buildings. This instrumentation is excluded from normal Release.

## River progression fixture â€” confirmed 2026-11-03

- Vanilla `UNIT_WARRIOR` is absent from this XML collection (`getInfoTypeForString`
  returned -1). Use verified C2C IDs for synthetic military tests, e.g.
  `UNIT_SCOUT` or `UNIT_CLUBMAN` in U_Land_CIV4UnitInfos.xml. Do not assume vanilla
  unit names merely because similarly named C++ APIs exist.

- `CySelectionGroup.pushMission` has a void wrapper. Native
  `pushMissionInternal` silently discards a non-appended order while `isBusy()`
  is true, even if the unit has already reached the previous destination.
  Refreshing `setMoves` does not end that animation. Before sending the next
  synthetic move, use the real five-argument `canStartMission` predicate and
  defer/retry on later gameUpdate callbacks. Confirmed by progression fixtures
  02/03 (discarded moves) and 04 (successful readiness-based dispatch).

## Optional culture/hero fixtures — confirmed 2026-11-03

- Registered `CvScreensInterface.screenMap` screens need `update(fDelta)`;
  the native dispatcher calls it even for a modal choice screen. A no-op
  implementation is appropriate when no frame-specific work is needed.
- Python `BuildingInfo.getSpecialBuildingType()` maps to C++
  `CvBuildingInfo::getSpecialBuilding()`, as registered in CyInfoInterface1.cpp.
  Do not copy the Python spelling into native diagnostic helpers.
- `BuildingInfo.getPrereqCultureLevel()` is not exported to Python on routeRev.
  Verify the XML field through native tests instead of inventing a wrapper.
- An old save can queue several module opt-in dialogs before custom screens.
  A visible custom screen can remain inactive until those dialogs are answered;
  `showScreen(POPUPSTATE_QUEUED, False)` alone does not prove input is active.
  Preserve the requested options when dismissing the legacy prompts.

## OpenCiv4 input dependencies - confirmed 2026-11-03

- C2C InputData imports `_core` and `_misc`, the original Python 2.4/x86
  wxPython modules. They do not exist in OpenCiv4's Python 2.7/x64 runtime;
  the import prevented CvScreensInterface, CvEventManager and BUG startup.
- The x64 DLL now publishes `Win32.isKeyDown(int virtualKey) -> bool` in
  `Sources/Win32.cpp` (only with C2C_OPEN_CIV4). InputData detects that actual
  capability and maps wx modifier/arrow codes to Windows virtual keys. The
  original engine retains `_core.App`/`_misc.GetKeyState` unchanged.
- Both paths and all mapped keys passed `Test/OpenCiv4InputData.py` on the
  real Python 2.4.1/x86 runtime; evidence is under
  `Build/OpenCiv4/tests/input-python24`. Do not add this method to a mock of
  an older DLL that does not actually publish it.

- OpenCiv4 demo2 omits engine-provided `shuffleList(count, CvRandom, list)`.
  Its x64 replacement is now explicitly bound in CyGameCoreUtilsInterface.cpp
  using the existing C2C shuffleArray; do not substitute Python random/shuffle
  or another RNG stream. WoodlandCycle and VolcanoCycle require this API.
- OpenCiv4 headless mode does not send windowActivation. C2C's onGameStart and
  onLoadGame now initialize the existing late caches on that runtime before
  gameplay events. Empty cache defaults are not a valid fix for missing lifecycle
  callbacks because they suppress normal wonder/unit/civic effects.
- For an external mod, OpenCiv4 injects CvModFolder.modFolder. SystemPaths must
  use that verified absolute path instead of inferring an installed mod from
  sys.executable (the engine deliberately reports the installed BtS executable).

- A 100-turn OpenCiv4 Codex run confirmed that the engine-owned
  `CyInterface().getGotoPlot()` stub returns integer -1, not a CyPlot. It caused
  35 `int has no attribute getX` failures in animal resource outcome checks.
  The x64 DLL now supplies `Win32.getGotoPlot() -> CyPlot` using the real native
  interface result, including an empty CyPlot sentinel in headless mode.
  CvOutcomeInterface selects that capability and retains the original engine
  method on x86. Never invent CyPlot.isNone or treat an integer as a plot.

## OpenCiv4 binding audit - confirmed 2026-11-04

- Native font measurement must run while the interactive graphics services
  are alive. In ui-c2c-contracts-18, a new post-window makeTooltip probe
  called ui_text_width after font teardown and crashed in oc4core (read0x3A8).
  Run actual C2C helpers in gameUpdate, then inspect their explicit PASS record
  and Python metadata after close. ui-c2c-contracts-19 passes this lifecycle
  with normal output save/exit0; never claim exit0 alone proves a smoke passed.

- C2C's City Management tab is `CvMainInterface.CITYTAB_ADMIN` (module
  constant0), not `CityTabTypes.CITYTAB_ADMIN`. The native enum exports only
  UNITS, BUILDINGS and WONDERS. The first city-admin probe in
  `ui-c2c-contracts-17` failed on this incorrect enum assumption; its later
  manual UI observation is separate from that failed automated probe.
  Use the real screen module's constant when calling `openCityTab`.

- Existing C2C native registrations are reused on x64; do not rebuild an
  independent gameplay API in the host. The audit and its raw inventories are
  documented in `DevExtras/OpenCiv4PythonCompatibility.md`.
- OpenCiv4-only additions now expose actual era/leader audio getters,
  `CvBuildingInfo.isAreaBorderObstacle`, and host spellings
  `gc.getGraphicOptionInfo` / `gc.getMAX_CIV_PLAYERS`. Original x86 scripts
  should retain C2C's existing names `getGraphicOptionsInfo` / `getMAX_PC_PLAYERS`.
- OpenCiv4-only `CyCity.getNumRealBuilding(type)` derives the non-free 0/1
  count from the real `hasBuilding` and `isFreeBuilding` wrappers. Free grants
  also set C2C's hasBuilding flag; a bare alias would be wrong. The original
  x86 API still lacks this method. No universal city/plot/unit isNone method
  was added. Check the actual return path and sentinel as before.
- Do not treat hasattr on a host-owned instance as proof of implementation:
  several OpenCiv4 classes return a zero-returning callable from __getattr__.
  Inspect the real declaration and backing service. The audit identifies 48
  provisional input-enum numeric differences and an undelivered active-screen
  callback. A drawn main interface does not prove its hotkeys/advisors work.
- `--exec-first` is already after load; `--exec` runs after interactive close.
  Registering a gameUpdate handler in --exec cannot capture the earlier game.
  Engine exit 0 also does not prove a Python --exec smoke succeeded; require
  the explicit success artifact and inspect PythonErr.log.

- OpenCiv4's host selection code also assumed city/unit/plot.isNone, which
  C2C does not bind. OpenCiv4Interface adapts its real selection services:
  city/unit absence is None; empty CyPlot.getX() is -1. CyPlot has no Python
  constructor; use an actual returned sentinel for tests. City selection does
  not establish the host's unit-selection plot. Do not add isNone or invent a
  constructor in tests to conceal these contract differences.

- Python2.4/x86 and Python2.7/x64 string-key dictionary order differs. The
  onUnitPromoted redirection loop consumed RNG and selected different actual
  promotions despite matching native AI scores. Use its captured original x86
  explicit key order (aPromotionRedirectOrder), preserving early-break behavior.
  Do not "fix" this with arbitrary sorting or new RNG calls. See OpenCiv4Snofru.md.

- `CySelectionGroup.isBusy()` is not bound (movement-smoke-01). Use the real
  five-argument `canStartMission(mission, data1, data2, plot, testVisible)`
  predicate when preparing a movement fixture. `getMissionData2` is also
  absent; diagnostics may read `getMissionType` and `getMissionData1`.
  Verified in CySelectionGroupInterface.cpp and CySelectionGroup.cpp.

- A loaded save's sync seed is not necessarily its serialized seed. This
  C2C build's CvMap::read calls InitFogDecay(true), advancing CvRandom once
  per plot even with MODDERGAMEOPTION_FOGWAR_DECAY off. The single-map Snofru
  fixture advances24800 draws:829749045->4205244757. Save/reload tests must
  verify this exact existing transition; never reset the live seed or skip
  load callbacks to make an equality assertion pass. See CvMap.cpp,
  CvPlot::InitFogDecay and CvRandom::get. SmokeCampaignReload is for headless0
  single-map loads; graphical map setup can introduce additional native calls.

- OpenCiv4's --exec runner does not set __file__. A post-window validation
  hook raised NameError when the collector tried deriving a sibling path
  from it. Pass a resolved path from the launcher and record its hash.
  Evidence: python-audit/interactive-shutdown-01 (failed hook, clean native
  close/output), corrected interactive-shutdown-02. Its actual bundled2.7
  ctypes module can call the native adapter's completion export; this is
  OpenCiv4 test instrumentation, not a new C2C Python2.4 API or test double.
- oc4screens.modalUp() does not cover C2C's Python information overlay.
  Verify the actual window after dismissing that overlay before writing
  READY. An input-guard rejection means the action/refresh needs a fresh
  observation; never infer that a popup was dismissed from the command alone.

- CvPlayerColorInfo binds getColorTypePrimary only in CyInfoInterface3.cpp.
  getColorTypeSecondary is not a Python method, despite existing in C++.
  The UI diagnostic witness09 called it incorrectly and was stopped before
  advancing any turn. Use the actual primary getter for border diagnostics;
  verify/add a real binding before any future service needs the secondary.

- Original Python2.4/x86 CyTranslator.getText requires a byte-string key
  (the binding takes const char*). CyCity.getNameKey returns unicode. Encode
  that key explicitly before a direct translator lookup; unicode is valid
  inside the argument tuple. The newer x64 Boost.Python accepts unicode keys,
  so a diagnostic that passes there can still fail on x86. Confirmed by the
  normal-Codex reference06 ArgumentError and its runtime binding signature.

## City acquisition event contract - confirmed 2026-11-05

- C2C cityAcquired has six arguments: oldOwner, newOwner, city, conquest,
  trade, autoRaze. CvPlayer::acquireCity passes pOldCity BEFORE migration or
  autoraze, so city.getOwner() still reports oldOwner. Use the explicit
  newOwner argument for the recipient; retain coordinates/founding turn from
  the event object. Do not assert that its owner already changed.
- The first read-only Snofru observer incorrectly assumed new ownership and
  aborted at native772. Installation/saves were restored; that run is invalid
  as a 100-turn result. Seven actual Python2.4 observer cases now cover the
  old-city object, conquest, trade, autoraze, raze and lifecycle guards.
  Evidence: Build/PersistentRoadRequests_2026-11-04/python24-city-events.log,
  Sources/CvPlayer.cpp and Sources/CvDllPythonEvents.cpp.
