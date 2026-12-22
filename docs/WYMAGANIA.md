# Opis główny
System zawiera dwie części: treningową oraz inferencji. Celem systemu jest trening oraz porównanie modeli przy predykcji logarytmicznej stopy zwrotu złota w k-dniowym horyzoncie oraz innych zmiennych potrzebnych do decyzji kupna/sprzedaży dla inwestora, a następnie codzienne wykonywanie predykcji.
System ma pomagać w zarządzaniu ryzykiem przy inwestowaniu oraz zbadać możliwości predykcyjne modeli pod artykuł naukowy.

## Użytkownicy i decyzja
1. Inwestor: na podstawie dolnego kwantyla prognozy ustala wielkość pozycji tak, aby strata w złym scenariuszu nie przekroczyła przyjętego progu.
2. Czytelnik artykułu: chce wiedzieć, czy któryś model opisuje rozkład zwrotów lepiej niż proste punkty odniesienia i w jakich okresach.

## Wymagania funkcjonalne
1. Model zwraca kwantyle logarytmicznego zwrotu od 5% do 95%. Na cenę zamienia
   je osobna funkcja.
2. Horyzont k jest parametrem: 20, 60, 90 i 120 sesji. Wiersz t wchodzi
   do treningu tylko, gdy t + k <= T.
3. Każdy model jest porównywany z dryfem i z przedziałem o stałej szerokości
   w tym samym podziale walk-forward, także w podokresach.
4. Codziennie po zamknięciu notowań system dopisuje prognozę do dziennika,
   a po k sesjach dopisuje rozliczenie. Drugie uruchomienie tego samego dnia
   niczego nie dubluje.
5. Nowy model to jeden plik i wpis w konfiguracji. Nowa zmienna nie wymaga
   zmian w kodzie modeli.
6. Nowy model zastępuje bieżący tylko wtedy, gdy wygra z nim na prognozach
   na żywo według reguły ustalonej przed porównaniem.
7. System ostrzega, gdy pokrycie przedziału 80% w ostatnich N prognozach
   spadnie poniżej progu P.

## Zasady stałe
- Każdy odczyt danych ma parametr „stan wiedzy na chwilę T”.
- Backtest i praca na żywo używają tego samego kodu.
- Z każdego wpisu w dzienniku da się wskazać dane, konfigurację, model i commit.
- Testy nie łączą się z siecią i nie zależą od bieżącej daty.

## Poza zakresem
- Składanie zleceń i połączenie z brokerem.
- Aktywa inne niż złoto.
- Prognozy częstsze niż raz dziennie.
- Interfejs graficzny. Wyniki to pliki i wykresy.

## Porażka
System zawiódł, gdy:
- test wykryje wyciek danych,
- wpisu z dziennika nie da się odtworzyć,
- w dzienniku jest luka bez zapisanej przyczyny.