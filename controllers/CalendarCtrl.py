# -*- encoding:utf-8 -*-
from datetime import datetime, timedelta
from typing import Dict

"""
    calculates the dates of the liturgical year
    calculates the moving holidays of the universal calendar
"""
class CalendarRom():
    def __init__(self):
        pass
    
    def liturgical_year(self, year: int):
        a = year % 19
        b = year // 100
        c = year % 100
        d = b // 4
        e = b % 4
        f = (b + 8) // 25
        g = (b - f + 1) // 3
        h = (19 * a + b - d - g + 15) % 30
        i = c // 4
        k = c % 4
        l = (32 + 2 * e + 2 * i - h - k) % 7
        m = (a + 11 * h + 22 * l) // 451
        month = (h + l - 7 * m + 114) // 31
        day = ((h + l - 7 * m + 114) % 31) + 1
        easter = datetime(year, month, day)
        chrismas = datetime(year, 12, 25)

        # Cycle of Chrismas
        # 4e dimanche de l'Avent : le dimanche qui précède Noël (7 jours avant si Noël est un dimanche)
        sun_adv_4 = chrismas - timedelta(days=chrismas.weekday() + 1)
        sun_adv_1 = sun_adv_4 - timedelta(days=21)
        sun_adv_3 = sun_adv_4 - timedelta(days=7)
        cycle_chrismas = {
            sun_adv_1: 'sun_advent_1',
            sun_adv_1 + timedelta(days=7): 'sun_advent_2',
            sun_adv_3: 'sun_advent_3',
            sun_adv_3 + timedelta(days=3): 'wed_4tps_advent',
            sun_adv_3 + timedelta(days=5): 'fri_4tps_advent',
            sun_adv_3 + timedelta(days=6): 'sat_4tps_advent',
            sun_adv_4: 'sun_advent_4',
        }
        # Féries de l'Avent jusqu'au 23 décembre ; le 24 est la vigile de Noël, au sanctoral
        for week in range(1, 5):
            for i, day_name in enumerate(('mon', 'tue', 'wed', 'thu', 'fri', 'sat'), 1):
                feria = sun_adv_1 + timedelta(days=(week - 1) * 7 + i)
                if feria < chrismas - timedelta(days=1):
                    cycle_chrismas.setdefault(feria, f'{day_name}_advent_{week}')
        # Dimanche dans l'octave : celui du 26 au 31 décembre, omis si Noël est un dimanche
        sun_octave = sun_adv_4 + timedelta(days=7)
        if sun_octave > chrismas:
            cycle_chrismas[sun_octave] = 'sun_christmas'
        # Saint Nom de Jésus : dimanche du 2 au 5 janvier, à défaut le 2 janvier
        january_2 = datetime(year, 1, 2)
        first_sunday = january_2 + timedelta(days=6 - january_2.weekday())
        cycle_chrismas[first_sunday if first_sunday.day <= 5 else january_2] = 'holy_name'

        # Cycle of Epiphany
        # Sainte Famille : le dimanche qui suit le 6 janvier, puis un dimanche par semaine
        # jusqu'à la Septuagésime
        epiphany = datetime(year, 1, 6)
        septuagesima = easter - timedelta(days=63)
        dimanche = epiphany + timedelta(days=(6 - epiphany.weekday()) or 7)
        cycle_epiphany = {dimanche: 1}
        for n in range(2, 7):
            dimanche += timedelta(days=7)
            if dimanche >= septuagesima:
                break
            cycle_epiphany[dimanche] = f'sun_epi_{n}'

        # Cycle of Lent — assign explicit IDs for Sundays and key days; generic for others
        cycle_lent = {
            septuagesima: 'septuagesima',
            easter - timedelta(days=56): 'sexagesima',
            easter - timedelta(days=49): 'quinquagesima',
            easter - timedelta(days=46): 'ash_wednesday',
        }
        
        # Calculate Lent weeks with proper day names
        # Lent starts on Ash Wednesday (46 days before Easter)
        ash_wednesday = easter - timedelta(days=46)
        
        # Add the three days after Ash Wednesday
        cycle_lent[ash_wednesday + timedelta(days=1)] = 'ash_thursday'  # Thursday after Ash Wednesday
        cycle_lent[ash_wednesday + timedelta(days=2)] = 'ash_friday'    # Friday after Ash Wednesday
        cycle_lent[ash_wednesday + timedelta(days=3)] = 'ash_saturday'  # Saturday after Ash Wednesday
        
        # Six semaines, chacune du dimanche au samedi ; la 5e est celle de la Passion, la 6e la semaine sainte
        sun_lent_1 = ash_wednesday + timedelta(days=4)
        for week in range(1, 7):
            for i, day_name in enumerate(('sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat')):
                cycle_lent[sun_lent_1 + timedelta(days=(week - 1) * 7 + i)] = f'{day_name}_lent_{week}'

        # Cycle of Easter
        cycle_easter = {
            easter:'easter_sunday',
            easter + timedelta(days=1):'mon_easter', # Octave
            easter + timedelta(days=2):'tue_easter',
            easter + timedelta(days=3):'wed_easter',
            easter + timedelta(days=4):'thur_easter',
            easter + timedelta(days=5):'fri_easter',
            easter + timedelta(days=6):'sat_easter',
            easter + timedelta(days=7):'sun_easter', # Dim in albis
            easter + timedelta(days=14):'sun_easter_2',
            easter + timedelta(days=21):'sun_easter_3',
            easter + timedelta(days=28):'sun_easter_4',
            easter + timedelta(days=35):'sun_easter_5',
            easter + timedelta(days=36):'mon_rogations', # Rogations x3
            easter + timedelta(days=37):'tue_rogations',
            easter + timedelta(days=38):'wed_rogations',
            easter + timedelta(days=39):'thur_ascension', # Ascension
            easter + timedelta(days=42):'sun_easter_6' # Sunday after Ascension
        }
        
        # Cycle of Pentecost
        pentecost = easter + timedelta(days=49)
        cycle_pentecote = {
            pentecost - timedelta(days=1): 'vigil_pentecost',
            pentecost: 'pentecost',
            pentecost + timedelta(days=1): 'mon_pentecost',  # Octave
            pentecost + timedelta(days=2): 'tue_pentecost',
            pentecost + timedelta(days=3): 'wed_pentecost',  # 4tps
            pentecost + timedelta(days=4): 'thur_pentecost',
            pentecost + timedelta(days=5): 'fri_pentecost',  # 4tps
            pentecost + timedelta(days=6): 'sat_pentecost',  # 4tps
            pentecost + timedelta(days=11): 'thur_corpus_christi',  # Fête Dieu
            pentecost + timedelta(days=19): 'sacred_heart',  # Sacré-Cœur
        }

        # Dimanches après la Pentecôte. Le dernier avant l'Avent est toujours le 24e.
        # S'il y en a moins de 24, le 23e est omis ; s'il y en a plus, les dimanches
        # restants après l'Épiphanie (jusqu'au 6e) prennent place entre le 23e et le dernier.
        nb_sun_pent = (sun_adv_1 - pentecost).days // 7 - 1
        for n in range(1, nb_sun_pent):
            id_ = f'sun_pentecost_{n}' if n <= 23 else f'sun_epi_{n + 7 - nb_sun_pent}'
            cycle_pentecote[pentecost + timedelta(days=7 * n)] = id_
        cycle_pentecote[sun_adv_1 - timedelta(days=7)] = 'sun_pentecost_24'

        # Christ-Roi : dernier dimanche d'octobre
        october_31 = datetime(year, 10, 31)
        cycle_pentecote[october_31 - timedelta(days=(october_31.weekday() + 1) % 7)] = 'christ_king'

        # 4tps of september, rubriques 1960 : mercredi, vendredi et samedi après le 3e dimanche
        # de septembre, le 1er étant celui qui tombe du 1 au 7 (Rubriques générales, n. 19)
        september = datetime(year, 9, 1)
        third_sunday = september + timedelta(days=6 - september.weekday() + 14)
        cycle_pentecote.update({
            third_sunday + timedelta(days=3): 'wen_4tps_pentecost',
            third_sunday + timedelta(days=5): 'fri_4tps_pentecost',
            third_sunday + timedelta(days=6): 'sat_4tps_pentecost',
        })

        return cycle_chrismas, cycle_epiphany, cycle_lent, cycle_easter, cycle_pentecote

    def date_to_id_map(self, year: int) -> Dict[str, str]:
        """
        Returns a consolidated mapping for the given year:
          ISO date string (YYYY-MM-DD) -> id

        This provides the direct date -> id link, where the fiche filename is
        '<id>.txt'.
        """
        cy_chr, cy_epi, cy_lent, cy_easter, cy_pent = self.liturgical_year(year)
        merged: Dict[str, str] = {}
        for dct in (cy_chr, cy_epi, cy_lent, cy_easter, cy_pent):
            for dt, id_ in dct.items():
                merged[dt.strftime("%Y-%m-%d")] = id_
        return merged
