# Jednostki kolejowe — RailRoadRevolution (2026-10-28)

Gałąź RailRoadRevolution scala performance 6041e5b72 z dotychczasowym RailRoadRevolution 204f657e8. Praca odbywa się w istniejącym worktree Build/RailRoadRevolution; podstawowy checkout pozostaje na master.

## Jednostki i balans

| Jednostka | Epoka / technologie wymagane łącznie | Surowce wymagane łącznie | Siła | Ruch | Koszt | Utrzymanie bazowe |
|---|---|---|---:|---:|---:|---:|
| Pociąg pancerny | Industrial: Railroad + Machine Tools | Steel Ingots + Coal + Ammunition | 40 | 2 | 1250 | 4 |
| Ciężki pociąg pancerny | Atomic: Mechanized Warfare + Railroad | Steel Ingots + Petroleum Products + Ammunition | 60 | 2 | 2000 | 6 |
| Artyleria kolejowa | Industrial: Artillery + Railroad | Steel Ingots + Coal + Ammunition | 50 | 1 | 1800 | 5 |

Pociąg pancerny ulepsza się do ciężkiego pociągu. Pierwszy wariant ma jeden pierwszy strzał i bombardowanie 8; ciężki ma dwa pierwsze strzały i bombardowanie 16. Oba są przeznaczone do walki i obrony korytarzy kolejowych, bez premii obronnych terenu.

Artyleria kolejowa: +100% ataku na miasto, bombardowanie 32, collateral 125 / limit 85% / maksymalnie 12 jednostek, limit bezpośrednich obrażeń 95%, maksymalnie 5 sztuk na gracza. Zachowuje możliwość przechwycenia. Nie ulepsza się w zwykłą artylerię samobieżną, by nie tracić roli kolejowej.

Porównanie z bieżącymi jednostkami C2C: Rifleman 26, Trench Infantry 30, Early Tank / Armored Car 36, Tank 50; Light Artillery 30 i bombardowanie 14; Artillery 40 i bombardowanie 16. Przewaga nowych jednostek jest zamierzona. Koszt, utrzymanie i ograniczenie przestrzenne rekompensują wyższą siłę. Nie jest to pomiar balansu w długiej rozgrywce.

## Zasady ruchu i produkcji

- Wymagana opcja Map — Rail Road Revolution. Zwykłe drogi, autostrady, tunele i samo istnienie miasta nie zastępują kolei.
- Ruch i bezpośredni atak wymagają fizycznych torów drugiej warstwy na polu źródłowym i docelowym. Pathfinding używa tej samej reguły co ruch.
- Przy zniszczeniu torów pod jednostką pozostaje ona unieruchomiona do ich naprawy; nie dostaje awaryjnego ruchu po drodze.
- Obsługiwane są wszystkie typy drugiej warstwy: Railroad, Electric Railroad, Maglev, Vactrain, Gravity Train, Jumplane.
- Dostęp do terytorium i prędkość na własnej/obcej kolei pozostają zgodne z regułami Railroad Revolution. Fizyczna obecność torów nie daje prawa wstępu na cudze terytorium.
- Produkcja wymaga torów na polu miasta. Ulepszenie do jednostki kolejowej również wymaga torów na polu jednostki.
- Brak załadunku na transportowce, przerzutu lotniczego i desantu spadochronowego, także po uzyskaniu promocji.
- Bombardowanie z torów nie przemieszcza jednostki i może ostrzeliwać cel bez torów; bezpośrednie zajęcie takiego pola pozostaje niemożliwe.
- bRailOnly jest opcjonalnym polem XML, domyślnie false, z obsługą copyNonDefaults i checksum. Flaga jest dopisana na końcu CvUnitInfo, bez przesuwania starych pól. Zwykłe jednostki mają tani bypass tej reguły.
- Naprawiono również stary warunek PassableRouteNeededs, który sprawdzał tylko dwa pierwsze indeksy tras.

Artyleria kolejowa została przeniesiona z opcjonalnego Dieselpunk do głównego U_Land_CIV4UnitInfos.xml. Usunięto jej dawną definicję z modułu i przeniesiono art define do pliku głównego, aby aktywny Dieselpunk nie tworzył duplikatu ani nie przywracał wymagań alternatywnej historii.

## Pochodzenie grafiki

Pociąg: [RCW Armored Trains](https://forums.civfanatics.com/resources/rcw-armored-trains.28117/), ramzay1945, podziękowania autora dla snafusmith. Wersja 2020-02-27, numer wersji 28748. Zaimportowano wariant Generic oraz komplet animacji MarkIV. Model nosi nazwę MarkIV.nif zgodną z odwołaniem KFM i potwierdzoną poprawką autora z wątku Russian Civil War (#77). Ikona pochodzi z dostarczonego AT icon.jpg i została przekonwertowana do DDS. Pozostałe warianty narodowe nie tworzą dodatkowych jednostek o identycznej funkcji.

Artyleria kolejowa: istniejący model C2C 320mm z Dieselpunk (snafusmith / Xenomorph, zgodnie z historią wykorzystania modelu na CivFanatics). Nie importowano kilku kopii tej samej artylerii z Quot Capita, A New Dawn i WWI. Istniejąca grafika 320mm jest w bazowych zasobach C2C.

## Walidacja i odtwarzanie

Nowy test Test/RailroadUnitsRegression.py wykonuje rzeczywiste funkcje produkcyjne C++ dla 169 par tras, przerw w korytarzu, miasta z samą autostradą, wody, wyłączonej opcji i zniszczonych torów pod jednostką. Weryfikuje też technologie, wymagania AND surowców, przewagę siły nad jednostkami odniesienia, bramki transportu/ulepszenia i kompletność odwołań NIF/KFM/tekstur.

Testy regresji warstw oraz cache/wyboru tras są zapisane w Build/RailUnits_2026-10-28/tests.json i odpowiadających logach. Test integracji performance wymaga ukończonego commita merge, ponieważ sprawdza ancestry HEAD i dane zapisane w Git.

Build wykorzystuje jeden wspólny katalog Build/ReachableDemand_2026-10-23/after/Build/RecalculatedReference, źródła z istniejącego worktree oraz wspólny Build/deps. Poprzednia użyteczna para DLL/PDB i konfiguracja zostały zachowane w małym archiwum w katalogu wynikowym. Nie tworzono nowej pełnej kopii gry. Nie uruchamiano gry ani nie zmieniano zapisów gracza.

Nie potwierdzono jeszcze wyglądu i animacji nowych modeli wewnątrz silnika gry. Testy strukturalne grafiki oraz kompilacja DLL nie zastępują tej kontroli.
