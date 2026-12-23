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
