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
2. Diagnostyka: `8135a4b7d` / performance `c9d277e6c`; oba DLL skompilowane.
3. Oba profile ukończone: pełna rekalkulacja, warmup wyłączony, tury 744-746.
   Median UPDATE_MOVES: performance 25.616 s / routeRev 37.485 s.
   Mediana odwiedzonych węzłów ścieżek: 9.904 mln / 19.967 mln.
   Mediana iteracji kandydatów kontraktów: 57.098 mln / 135.945 mln.
   To diagnostyka przyczyn pracy, nie końcowe porównanie lekkich DLL.
4. Oddzielne poprawki oraz native testy VC71:
   - `a17e310b9` / `af28837fe`: odrzucenie nieobsługiwanej budowy drogi;
     1152 kombinacje, identyczne wyniki.
   - `08eac6788` / `354dfd27a`: ścisły limit ścieżki na podstawie punktacji;
     842400 granic i 20000 sekwencji, identyczny wybór/tie order.
   - `05b038b65` / `8e0ce9049`: lista kandydatów na jedno makeContract;
     144000 przypadków, identyczny wybór i wywołania ścieżek, mniej iteracji.
5. Końcowe pomiary ukończone: osiem lekkich uruchomień, po dwie próby
   każdego wariantu; tury 744–749 po odrzuceniu rozruchu, 12 pomiarów/wariant.
   routeRev: 50,89 → 41,33 s (−18,8%); performance: 38,32 → 37,29 s
   (−2,7%, mała różnica na tle zmienności prób). Narzut moda względem
   zoptymalizowanego performance: 10,8%, wcześniej 32,8%.
6. Zweryfikowano pełną rekalkulację, brak błędów Python oraz przywrócenie
   instalacji i nienaruszony oryginalny sejw. Raport i tabele pamięci:
   [AIOptimizationResults_2026-10-13.md](AIOptimizationResults_2026-10-13.md).

Nie uruchamiać kompilacji ani testów CPU równolegle do benchmarków gry.
Kompilacja VC71, Python w grze 2.4. Pliki C++ zachować w Latin-1.
