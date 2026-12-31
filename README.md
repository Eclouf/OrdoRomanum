# <p align="center">![image](https://github.com/Eclouf/OrdoRomanum/blob/215a381a439bf968f4a3970dd0a29b2987b7678e/ordo200x200.png)</p>

# <p align="center">OrdoRomanum</p>

OrdoRomanum is a project for a perpetual liturgical calendar and ordo according to the Roman rite of the Catholic Church. Its aim is to provide information on the office, Mass and particularities of each day of the year. This project is inspired by [DivinumOfficium](https://github.com/DivinumOfficium) and [Theochrone](https://github.com/paucazou/theochrone).

## Research goal

To give the traditional Roman liturgical ordo (1962) for a given date. The 1955 rubrics are also available,
and the calendar of 1954, before the simplification of 1955 (office, commemorations and Vespers; the texts of the hours
and of the Mass will follow). Both for the universal calendar only. This includes :

- The office and its particularities for the given day.
- The mass and its particularities
- The liturgical colour
- The degree of the feast
- And other things ...

## Usage

Python 3.13 or later.

```
python -m pip install -r requirements.txt
python main.py                     # application window
python main.py --web               # same interface in the browser
python commandlines.py --help      # command line
python commandlines.py calendar 2026 --rubriques 1955
```

The window and the browser show the same pages (`views/web`), served by your own computer only. On Linux the window
needs WebKitGTK (see `install.sh`); without it the application opens the browser. macOS and Linux have not been tested yet.

## 🛠️ Languages and Frameworks

- Core : *Python*
- GUI : *Toga* window showing the web interface of `views/web` (HTML, CSS, JavaScript, WSGI)
  
## Acknowledgements      
- [BenoitEirik](https://github.com/BenoitEirik)
