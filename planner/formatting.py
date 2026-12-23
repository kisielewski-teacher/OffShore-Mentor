"""Polski zapis liczb: spacja nierozdzielająca w tysiącach i przecinek dziesiętny."""
import math
import numbers

NBSP = "\u00a0"

# ustawienia liczb dla wykresów Vega (osie i dymki)
VEGA_LOCALE = {"decimal": ",", "thousands": NBSP, "grouping": [3], "currency": ["", f"{NBSP}zł"]}


def pl_number(value, decimals: int = 0, signed: bool = False) -> str:
    """1318000 -> „1 318 000”, (1.5, 2) -> „1,50”; `signed` dodaje „+” przed liczbą nieujemną."""
    value = round(float(value), decimals) + 0.0  # -0.0 -> 0.0
    text = f"{value:{'+' if signed else ''},.{decimals}f}"
    return text.replace(",", NBSP).replace(".", ",")


def pl_g(value) -> str:
    """Krótki zapis progów: 1.5 -> „1,5”, 15.0 -> „15”."""
    if isinstance(value, str):  # AppTest podaje format_func suwaka gotowy napis
        value = float(value.replace(",", "."))
    return f"{value:g}".replace(".", ",")


def pl_cell(value):
    """Formatowanie komórki tabeli; tekst i wartości logiczne zostają bez zmian."""
    if value is None:
        return ""
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        return value
    if math.isnan(value):
        return ""
    return pl_number(value, 0 if float(value).is_integer() else 2)

# nazwy kolumn z kodu -> nagłówki widoczne dla ucznia (tabele, dymki wykresów)
COLUMN_LABELS = {
    "fault_id": "Usterka",
    "turbine_id": "Turbina",
    "start": "Start [h]",
    "end": "Koniec [h]",
    "vessel_id": "Nr statku",
    "vessel_name": "Statek",
    "cost_pln": "Koszt [PLN]",
    "priority": "Priorytet",
    "distance_km": "Odległość [km]",
    "transit_h": "Rejs w jedną stronę [h]",
    "win_id": "Okno pogodowe",
    "note": "Uwagi",
    "power_mw": "Moc turbiny [MW]",
    "day": "Dzień",
    "new_faults": "Nowe usterki",
    "resolved_today": "Naprawione",
    "backlog_after": "Backlog po dniu",
    "cost_today": "Koszt dnia [PLN]",
    "cumulative_cost": "Koszt narastająco [PLN]",
}
