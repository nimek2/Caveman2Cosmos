# Diagnostyka i optymalizacja AI: performance / routeRev

Punkt wyjścia: `performance=f55e1f519`, `routeRev=9e1612aa6`.
Sejw: Snofru-standard4, Atomic, 124x200, 73 miasta, 3863 jednostki.
Oryginał oraz instalacja pozostają nienaruszone; testy używają kopii i ALTROOT.

## Ustalenia użytkownika

- Każda poprawka w osobnym commicie, diagnostyka i raport osobno.
- Najpierw pomiary i tanie poprawy decyzji AI, potem cache dla potwierdzonych powtórzeń.
- Zmiany ogólne przenieść także do performance i sprawdzić tam.
- Można mierzyć kilka poprawek razem, zachowując testy poprawności i osobne commity.
- Dodatkowe checkpointy tylko przy zachowaniu kontekstu: cache wymaga rozruchu,
  rekalkulacja jest obowiązkowa, a RNG/stany późniejszych tur różnią się między regułami.
- Na końcu porównanie tur jedna po drugiej i pamięci trzech wariantów.
- 30 tur było przykładem; długość prób dobrać do informacji z diagnostyki.

## Stan prac

1. Rozpoznanie narzędzi i branchy zakończone; śledzone pliki czyste.
2. Rozbudowa diagnostyki AI: w toku. Profiling oddzielony od lekkiego pomiaru.
3. Profile performance i obecnego routeRev: oczekują.
4. Poprawki i testy: oczekują wyników profilu.
5. Portowanie oraz końcowe pomiary: oczekują.

Nie uruchamiać kompilacji ani testów CPU równolegle do benchmarków gry.
Kompilacja VC71, Python w grze 2.4. Pliki C++ zachować w Latin-1.
