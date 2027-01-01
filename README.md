# <p align="center">![image](https://github.com/Eclouf/OrdoRomanum/blob/215a381a439bf968f4a3970dd0a29b2987b7678e/ordo200x200.png)</p>

# <p align="center">OrdoRomanum</p>

OrdoRomanum is a project for a perpetual liturgical calendar and ordo according to the Roman rite of the Catholic Church. Its aim is to provide information on the office, Mass and particularities of each day of the year. This project is inspired by [DivinumOfficium](https://github.com/DivinumOfficium) and [Theochrone](https://github.com/paucazou/theochrone).

## Research goal

To give the traditional Roman liturgical ordo (1962) for a given date. The rubrics of 1955, those of 1954, before
the simplification of 1955, and those of 1939 are also available, for the universal calendar only. This includes :

- The office and its particularities for the given day.
- The mass and its particularities
- The liturgical colour
- The degree of the feast
- And other things ...

## Usage

Python 3.13 or later.

```
python -m pip install -r requirements.txt
python main.py                     # desktop application
python main.py --web               # the ordo as web pages, in the browser
python commandlines.py --help      # command line
python commandlines.py calendar 2026 --rubriques 1955
```

The desktop application calls the ordo engine directly: no server, no web page, no Internet.

- The calendar by week, month or year, or as a list, next to what must be said on the chosen day, in short or hour by hour
- A search box (`Ctrl+F`) for a date (`25 décembre 2030`, `mars 2028`), a feast, a commemoration, a colour, a rank or a
  weekday, alone or together (`violet mars`), and, when asked, for the texts of the Mass, the office and the martyrology
- Light and dark colours, printing and PDF of a day, a week, a month, a year or a search

The web pages (`views/web`) are a separate interface, served by your own computer only.
macOS and Linux have not been tested yet.

## 🛠️ Languages and Frameworks

- Core : *Python*
- Desktop application (`views/GUI`) : *Qt* (PySide6)
- Web pages (`views/web`) : HTML, CSS, JavaScript, WSGI
  
## Acknowledgements      
- [BenoitEirik](https://github.com/BenoitEirik)
