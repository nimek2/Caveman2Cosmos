# Performance na Snofru — 21.10.2026

**Średni czas tury: 28.020 s** z wszystkich 10 ukończonych odstępów 742–751. Mediana 28.688 s. Po pominięciu dwóch pierwszych odstępów: 30.713 s/turę (744–751); wcześniejsze okno porównawcze Snofru 744–750: 30.366 s/turę.

Jeden przebieg aktualnego `performance`, commit `a02d1b4c184afad3e2ebe42542f97f97d3517aa5`. Ta sama gotowa diagnostyczna DLL co w pomiarze dużego zapisu. Bez kompilacji, nowych testów natywnych i uruchamiania wcześniejszych wersji. Wczytanie i pełna rekalkulacja nie wchodzą do średniej.

| Odstęp tury | Czas, s |
| --- | ---: |
| 742 | 14.334151 |
| 743 | 20.162056 |
| 744 | 26.833462 |
| 745 | 25.865067 |
| 746 | 28.267738 |
| 747 | 29.107468 |
| 748 | 30.920883 |
| 749 | 34.757156 |
| 750 | 36.812271 |
| 751 | 33.136719 |

## Integralność

- Ukończono 10/10 odstępów. Przywrócono i sprawdzono 693 plików instalacji/INI; 2 zapisów gracza oraz źródłowy Snofru zachowały nazwy i SHA256. PythonErr pusty; brak tracebacków i rozbieżności w próbkowanych kontrolach carrier/geografii.
- Snofru SHA256: `0744E0047E5D7DB0493DBFAA3058F2EC78F9D32160B24C3AA1991E4AFE887226`.
- DLL SHA256: `52980E9EAD7A0C62DE8314F16DD3553A9BCEEFB2C2FA1937577554D238178650`.
- Wcześniejszy duży zapis: 66,765 s/turę w głównym oknie, ale cały przebieg pozostał niezaliczony (11/12, ostatni odstęp utknął). To inna mapa i etap gry; szczegóły w [raporcie dużego zapisu](PerformanceAIRetry_2026-10-21.md).

Dane: [PerformanceSnofru_2026-10-21.json](PerformanceSnofru_2026-10-21.json). Pełne logi: `Build/PerformanceSnofru_2026-10-21/performance-snofru-10`.
