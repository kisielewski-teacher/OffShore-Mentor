"""Buduje PODRECZNIK_UCZNIA.pdf.

Treść podręcznika jest w tym pliku, a wszystkie rysunki powstają przy budowaniu
z danych programu. Po zmianie w aplikacji popraw tekst i uruchom (test
tests/test_podrecznik.py przypomina o tym):

    python tools/podrecznik.py

Wymaga (tylko do budowania, nie do działania aplikacji): reportlab, matplotlib.
"""
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.lib.utils import ImageReader  # noqa: E402
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    CondPageBreak,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from planner.mentor import QUIZ, TASKS  # noqa: E402
from planner.optimizer import (  # noqa: E402
    SOLVER_MAX_FAULTS,
    SOLVER_START_STEP_H,
    SOLVER_TIME_LIMIT_S,
    solve_optimal_schedule,
)
from planner.plan import (  # noqa: E402
    DEFAULT_ENERGY_PRICE_PLN_MWH,
    gen_faults,
    gen_vessels,
    gen_windows,
    plan_repairs,
    synthetic_wind,
    total_lost_energy_mwh,
    transit_time_km,
    haversine,
)
from planner.simulate import run_rolling_simulation  # noqa: E402
from tools.podrecznik_odcisk import fingerprint  # noqa: E402

OUT = ROOT / "PODRECZNIK_UCZNIA.pdf"
PORT_LAT, PORT_LON = 54.580, 16.860  # Ustka
EDITION = "Wydanie: grudzień 2026"
DEFAULT_FAULTS = 40  # domyślna wartość suwaka w streamlit_app.py
PRICE = int(DEFAULT_ENERGY_PRICE_PLN_MWH)

TEAL, NAVY = colors.HexColor("#0D9488"), colors.HexColor("#0F2A3D")
GRAY, AMBER = colors.HexColor("#64748B"), colors.HexColor("#B45309")
LINE = colors.HexColor("#E2E8F0")
WIDTH = A4[0] - 36 * mm

_FONTS = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
for _name, _file in (("D", "DejaVuSans"), ("DB", "DejaVuSans-Bold"),
                     ("DI", "DejaVuSans-Oblique"), ("DBI", "DejaVuSans-BoldOblique")):
    pdfmetrics.registerFont(TTFont(_name, _FONTS / f"{_file}.ttf"))
pdfmetrics.registerFontFamily("D", normal="D", bold="DB", italic="DI", boldItalic="DBI")


def _style(name, **kw):
    base = dict(fontName="D", fontSize=10.2, leading=14.5, textColor=NAVY, spaceAfter=6)
    base.update(kw)
    return ParagraphStyle(name, **base)


BODY = _style("body", alignment=TA_JUSTIFY)
CELL = _style("cell", fontSize=9.4, leading=12.5, spaceAfter=0)
HEAD = _style("head", fontName="DB", fontSize=9.4, leading=12.5, textColor=colors.white, spaceAfter=0)
H1 = _style("h1", fontName="DB", fontSize=16, leading=20, textColor=TEAL, spaceBefore=8, spaceAfter=8)
H2 = _style("h2", fontName="DB", fontSize=12.5, leading=16, spaceBefore=6)
PART = _style("part", fontName="DB", fontSize=20, leading=26, textColor=TEAL, alignment=TA_CENTER)
SUB = _style("sub", fontSize=13, leading=17, alignment=TA_CENTER, spaceAfter=14)
NOTE = _style("note", fontName="DI", alignment=TA_JUSTIFY)
ACTION = _style("action", fontName="DI", textColor=AMBER)
CAPTION = _style("caption", fontName="DI", fontSize=8.8, leading=12, textColor=GRAY, alignment=TA_CENTER)
QUESTION = _style("q", fontName="DB", textColor=AMBER, spaceAfter=3)
CODE = _style("code", fontName="Courier", fontSize=9, backColor=colors.HexColor("#F1F5F9"), borderPadding=5)


def P(text, style=BODY):
    return Paragraph(text, style)


def bullets(*items):
    return [Paragraph(t, _style("li", leftIndent=14, bulletIndent=2, spaceAfter=3), bulletText="•")
            for t in items]


def box(text, title="» Co powiedzieć", color=TEAL, fill="#E6FFFB"):
    t = Table([[[P(f"<b>{title}</b>", _style("bt", textColor=color, spaceAfter=3)), P(text)]]], colWidths=[WIDTH])
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 1, color), ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(fill)),
        ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
    ]))
    return [t, Spacer(1, 8)]


def table(header, rows, widths):
    data = [[P(h, HEAD) for h in header]] + [[P(c, CELL) for c in r] for r in rows]
    t = Table(data, colWidths=[WIDTH * w for w in widths], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.5, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return [t, Spacer(1, 8)]


def picture(source, caption, width=1.0):
    w, h = ImageReader(source).getSize()
    if hasattr(source, "seek"):
        source.seek(0)
    draw_w = WIDTH * width
    return [Image(source, width=draw_w, height=draw_w * h / w), P(caption, CAPTION)]


def part(number, title, intro):
    return [PageBreak(), P(f"CZĘŚĆ {number}", PART), P(title, SUB), P(intro)]


def chapter(title):
    return [CondPageBreak(45 * mm), P(title, H1)]


def section(title):
    return [CondPageBreak(30 * mm), P(title, H2)]


def qa(question, answer):
    return [CondPageBreak(25 * mm), P(f"P: {question}", QUESTION), P(f"O: {answer}")]


# ------------------------------ rysunki z programu ------------------------------


def _png(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf


def comparison_data():
    """Domyślny scenariusz aplikacji policzony obiema metodami."""
    faults, windows, vessels = gen_faults(DEFAULT_FAULTS), gen_windows(14), gen_vessels()
    wind = synthetic_wind(windows, 14 * 24)
    plans = [
        plan_repairs(faults, windows, vessels),
        solve_optimal_schedule(faults, windows, vessels, energy_price_pln_mwh=PRICE,
                               horizon_h=14 * 24, wind=wind)[:2],
    ]
    out = []
    for schedule, cost in plans:
        lost = total_lost_energy_mwh(faults, schedule, 14 * 24, wind) * PRICE
        out.append((sum(r["start"] is None for r in schedule), cost / 1e6, (cost + lost) / 1e6))
    return out


def comparison_caption(data):
    """Wniosek zgodny ze słupkami (wynik solvera zależy od czasu, jaki zdążył dostać)."""
    heuristic, solver = data
    cost = round(solver[1], 2) - round(heuristic[1], 2)
    spends = "więcej na statki" if cost > 0 else "mniej na statki" if cost < 0 else "na statki tyle samo"
    missed = heuristic[0] - solver[0]
    noun = "usterkę" if missed == 1 else "usterki" if missed % 10 in (2, 3, 4) and missed % 100 not in (12, 13, 14) else "usterek"
    repairs = f"naprawia o {missed} {noun} więcej" if missed > 0 else "naprawia tyle samo usterek"
    total = "niższy" if solver[2] < heuristic[2] else "taki sam"
    return f"Solver wydaje {spends}, {repairs}, a koszt razem ze stratą ma {total}."


def fig_comparison(data):
    fig, axes = plt.subplots(1, 3, figsize=(9, 3))
    titles = ("Niezaplanowane usterki", "Koszt serwisu [mln PLN]", "Koszt + strata [mln PLN]")
    for i, (ax, title) in enumerate(zip(axes, titles)):
        values = [d[i] for d in data]
        bars = ax.bar(["Heurystyka", "Solver"], values, color=["#64748B", "#0D9488"])
        ax.bar_label(bars, labels=[f"{v:.0f}" if i == 0 else f"{v:.2f}" for v in values], fontsize=8)
        ax.set_title(title, fontsize=9)
        ax.tick_params(labelsize=8)
        ax.margins(y=0.15)
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return _png(fig)


def fig_map():
    faults = gen_faults(DEFAULT_FAULTS)
    far = max(faults, key=lambda f: haversine(PORT_LAT, PORT_LON, f.lat, f.lon))
    km = haversine(PORT_LAT, PORT_LON, far.lat, far.lon)
    fig, ax = plt.subplots(figsize=(7, 6))
    ax.set_facecolor("#EAF6FF")
    ax.scatter([f.lon for f in faults], [f.lat for f in faults], s=45, color="#007BFF",
               edgecolor="white", label="Turbiny z usterkami")
    ax.plot([PORT_LON, far.lon], [PORT_LAT, far.lat], color="#0D9488", linewidth=2)
    ax.scatter([far.lon], [far.lat], s=130, color="#B91C1C", edgecolor="white",
               label=f"Najdalsza turbina: {km:.0f} km od portu")
    ax.scatter([PORT_LON], [PORT_LAT], s=170, marker="s", color="#F2B705", edgecolor="white",
               label="Port bazowy — Ustka")
    ax.set_title("Schemat: farma wiatrowa na Bałtyku i port bazowy", color="#0F2A3D")
    ax.set_xlabel("Długość geograficzna")
    ax.set_ylabel("Szerokość geograficzna")
    ax.set_aspect(1.73)  # 1° długości to na tej szerokości ok. 0,58° szerokości
    ax.set_xlim(16.2, 17.4)
    ax.set_ylim(54.52, 55.25)
    ax.grid(alpha=0.15)
    ax.legend(loc="lower left", fontsize=8)
    return _png(fig)


def fig_windows():
    days = 4
    windows = [w for w in gen_windows(14) if w.start < days * 24]
    fig, ax = plt.subplots(figsize=(9, 2.6))
    ax.axvspan(0, days * 24, color="#FDECEC")
    for w in windows:
        end = min(w.end, days * 24)
        ax.axvspan(w.start, end, color="#CCFBF1")
        ax.text((w.start + end) / 2, 0.5, f"okno\nHs {w.hs_m:.1f} m\nwiatr {w.wind_ms:.0f} m/s".replace(".", ","),
                ha="center", va="center", fontsize=8, color="#0F2A3D")
    ax.set_xlim(0, days * 24)
    ax.set_xticks(range(0, days * 24 + 1, 12))
    ax.set_yticks([])
    ax.set_xlabel("Czas [godziny od startu]")
    ax.set_title("Zielone: okno pogodowe. Czerwone: zła pogoda, statki czekają", fontsize=10, color="#0F2A3D")
    return _png(fig)


def _first_repair():
    """Pierwsza naprawa z domyślnego planu i jej usterka."""
    faults = gen_faults(DEFAULT_FAULTS)
    schedule, _ = plan_repairs(faults, gen_windows(14), gen_vessels())
    row = min((r for r in schedule if r["start"] is not None), key=lambda r: (r["start"], r["fault_id"]))
    return row, next(f for f in faults if f.fault_id == row["fault_id"])


def fig_operation():
    row, fault = _first_repair()
    speed = next(v.speed_kn for v in gen_vessels() if v.vessel_id == row["vessel_id"])
    transit = transit_time_km(row["distance_km"], speed)
    parts = [("Dopłynięcie", transit, "#278CFF"), ("Naprawa\nna turbinie", fault.repair_hours, "#2FA39A"),
             ("Powrót", transit, "#278CFF")]
    fig, ax = plt.subplots(figsize=(9, 2.4))
    start = 0.0
    for label, hours, color in parts:
        ax.barh(0, hours, left=start, color=color, edgecolor="white", height=1)
        ax.text(start + hours / 2, 0, f"{label}\n{hours:.1f} h".replace(".", ","), ha="center", va="center",
                fontsize=9, color="white", fontweight="bold")
        start += hours
    ax.set_xlim(0, start)
    ax.set_yticks([])
    ax.set_xlabel("Czas trwania operacji [h]")
    ax.set_title(f"Pełna operacja {row['fault_id']} ({row['vessel_name']}): tam + naprawa + z powrotem",
                 fontsize=10, color="#0F2A3D")
    return _png(fig)


def fig_backlog():
    days = 14
    faults = gen_faults(DEFAULT_FAULTS, arrival_horizon_h=days * 24)
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
    for count, color, label in ((1, "#B91C1C", "1 statek"), (4, "#0D9488", "4 statki")):
        snapshots, _ = run_rolling_simulation(faults, gen_windows(days), gen_vessels(count=count), days)
        x = [s.day + 1 for s in snapshots]
        axes[0].plot(x, [s.backlog_after for s in snapshots], "o-", color=color, label=label)
        axes[1].plot(x, [s.cumulative_cost / 1e6 for s in snapshots], "o-", color=color, label=label)
    for ax, title in zip(axes, ("Backlog (usterki w kolejce)", "Koszt statków narastająco [mln PLN]")):
        ax.set_title(title, fontsize=10, color="#0F2A3D")
        ax.set_xlabel("Dzień symulacji")
        ax.grid(alpha=0.2)
        ax.legend(fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return _png(fig)


def fig_gantt():
    schedule, _ = plan_repairs(gen_faults(DEFAULT_FAULTS), gen_windows(14), gen_vessels())
    rows = sorted((r for r in schedule if r["start"] is not None), key=lambda r: (r["start"], r["vessel_id"]))[:9]
    colors_by_vessel = {"V01": "#0D9488", "V02": "#007BFF", "V03": "#B45309"}
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for i, r in enumerate(rows):
        ax.barh(i, r["end"] - r["start"], left=r["start"], color=colors_by_vessel[r["vessel_id"]])
        ax.text((r["start"] + r["end"]) / 2, i, r["vessel_name"], ha="center", va="center", fontsize=6,
                color="white", fontweight="bold")
    ax.set_yticks(range(len(rows)), [r["fault_id"] for r in rows])
    ax.invert_yaxis()
    ax.set_xlim(left=0)
    ax.set_xlabel("Godzina od startu")
    ax.set_title("Pierwsze naprawy z domyślnego harmonogramu", fontsize=10, color="#0F2A3D")
    ax.grid(axis="x", alpha=0.25)
    ax.spines[["top", "right"]].set_visible(False)
    return _png(fig)


def _node(ax, x, y, w, h, text, color="#0D9488", fill="#E6FFFB"):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.4",
                                edgecolor=color, facecolor=fill, linewidth=1.2))
    ax.text(x, y, text, ha="center", va="center", fontsize=8, color="#0F2A3D")


def _arrow(ax, start, end):
    ax.annotate("", xy=end, xytext=start, arrowprops=dict(arrowstyle="->", color="#64748B"))


def fig_modules():
    fig, ax = plt.subplots(figsize=(9, 4.6))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 62)
    ax.axis("off")
    _node(ax, 50, 57, 56, 6, "streamlit_app.py — interfejs użytkownika (suwaki, zakładki, wykresy)")
    engines = [
        (13, "planner/plan.py\ndane, heurystyka,\nutracona energia"),
        (37, "planner/optimizer.py\nsolver MIP\n(PuLP/CBC)"),
        (63, "planner/simulate.py\nsymulacja\nwielodniowa"),
        (87, "planner/mentor.py\nai_mentor.py\ndiagnozy, mentor AI"),
    ]
    for x, text in engines:
        _node(ax, x, 40, 20, 11, text, "#2563EB", "#EFF6FF")
        _arrow(ax, (x, 53), (x, 46.5))
    for x, text in ((13, "planner/weather.py\n+ data/ (Bałtyk 2023–25)"), (37, "modules/visual.py\nmapa i animacja"),
                    (63, "viz/gantt.py\nwykres Gantta"), (87, "przygotuj_ai.ps1\nOllama + model")):
        _node(ax, x, 21, 20, 9, text, "#64748B", "#F1F5F9")
    _node(ax, 50, 6, 70, 6, "tests/ — testy automatyczne   •   assets/ — ikony   •   logs/ — dziennik",
          "#64748B", "#F8FAFC")
    return _png(fig)


def fig_algorithm():
    fig, ax = plt.subplots(figsize=(7, 7.2))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    steps = [
        (95, "START: usterki, okna pogodowe, statki"),
        (83, "1. Posortuj usterki: priorytet (1 → 3), potem godzina zgłoszenia"),
        (71, "2. Weź następną usterkę i przeglądaj okna od najwcześniejszego"),
        (59, "3. Okno spełnia progi Hs i wiatru?\nNIE → następne okno"),
        (45, "4. Dla każdego statku znajdź pierwszą wolną godzinę,\nod której zdąży (dojazd + naprawa + powrót)\ni nie przekroczy czasu pracy załogi\n"
             "Żaden statek nie zdąży → następne okno"),
        (30, "5. Wybierz statek, który skończy najwcześniej.\nZajmij mu godziny; nowy dzień pracy = dniówka"),
        (16, "6. Brak pasującego okna → usterka NIEZAPLANOWANA"),
        (4, "Są jeszcze usterki? Wróć do kroku 2. Jeśli nie — KONIEC"),
    ]
    heights = [5, 5, 5, 7, 11, 7, 5, 5]
    for (y, text), h in zip(steps, heights):
        _node(ax, 50, y, 82, h, text)
    for i in range(len(steps) - 1):
        _arrow(ax, (50, steps[i][0] - heights[i] / 2 - 0.6), (50, steps[i + 1][0] + heights[i + 1] / 2 + 0.6))
    return _png(fig)


# ------------------------------ treść ------------------------------


def story_intro():
    s = [Spacer(1, 20), P("⚓ OFFSHORE MENTOR", _style("t", fontName="DB", fontSize=25, leading=32, alignment=TA_CENTER)),
         P("Podręcznik ucznia", _style("t2", fontName="DB", fontSize=17, leading=22, textColor=TEAL, alignment=TA_CENTER)),
         P("Jak opowiadać o projekcie, co oznaczają wszystkie pojęcia i opcje w aplikacji<br/>"
           "oraz pełna instrukcja obsługi — krok po kroku", _style("t3", fontSize=11.5, leading=16, textColor=GRAY, alignment=TA_CENTER))]
    s += picture(fig_map(), "", 0.68)
    s += box("Symulator planowania serwisowania morskich farm wiatrowych offshore — okna pogodowe, priorytety "
             "usterek, czas tranzytu statków, koszty operacji i utracona energia, z porównaniem do rozwiązania "
             "optymalnego, symulacją wielodniową i trybem Mentor. Kontekst: polska energetyka wiatrowa na Bałtyku "
             "(cel 18+ GW mocy zainstalowanej do 2040 r.).", title="O czym jest projekt")
    s += [P("SDG 7 — czysta energia • SDG 9 — innowacje • SDG 13 — działania klimatyczne", CAPTION), P(EDITION, CAPTION)]

    s += [PageBreak(), P("Spis treści", H1)]
    toc = [
        ("CZĘŚĆ I — Jak opowiadać o projekcie", ["1. Dlaczego to ważne", "2. Krótkie przedstawienie aplikacji",
                                                 "3. Scenariusz pokazu na żywo", "4. Mocne zakończenie",
                                                 "5. Trudne pytania jury i gotowe odpowiedzi"]),
        ("CZĘŚĆ II — Słownik pojęć", ["6. Farma wiatrowa i statki serwisowe", "7. Usterka, okno pogodowe, progi",
                                      "8. Operacja, koszt, utracona energia", "9. Heurystyka a rozwiązanie optymalne"]),
        ("CZĘŚĆ III — Instrukcja obsługi", ["10. Instalacja i uruchomienie", "11. Panel parametrów",
                                            "12. Zakładka „Symulacja jednorazowa”",
                                            "13. Zakładka „Symulacja wielodniowa”", "14. Zakładka „Mentor”",
                                            "15. Rozwiązywanie problemów"]),
        ("CZĘŚĆ IV — Co dzieje się „pod maską”", ["16. Architektura i algorytmy", "17. Uproszczenia modelu",
                                                   "18. Ściąga pojęć"]),
    ]
    for title, items in toc:
        s.append(P(f"<b>{title}</b>", _style("toc", textColor=TEAL, spaceBefore=6)))
        s += [P(i, _style("toci", leftIndent=10)) for i in items]
    return s


def story_part1():
    s = part("I", "Jak opowiadać o projekcie",
             "To gotowy scenariusz prezentacji. Nie musisz uczyć się go na pamięć — potraktuj ramki "
             "„» Co powiedzieć” jako szkielet, a resztę opowiedz własnymi słowami. Mów spokojnie, patrz na "
             "odbiorców (nie tylko na ekran) i pokazuj aplikację tak, jak opisano w rozdziale 3.")
    s += chapter("1. Dlaczego to ważne — kontekst i problem")
    s.append(P("Polska planuje rozbudowę morskiej energetyki wiatrowej na Bałtyku do 18+ GW mocy do 2040 roku — to "
               "setki turbin stojących kilkadziesiąt kilometrów od brzegu. Każda turbina prędzej czy później się "
               "psuje, a naprawa na morzu to nie to samo co naprawa na lądzie: trzeba dopłynąć statkiem serwisowym "
               "(CTV), a to można zrobić tylko wtedy, gdy fale i wiatr są poniżej bezpiecznego progu. Do tego "
               "dochodzą dwa koszty: wynajęcie statku (dziesiątki tysięcy złotych za dzień) i prąd, którego zepsuta "
               "turbina nie produkuje."))
    s += box("„Polska buduje morskie farmy wiatrowe na Bałtyku — do 2040 roku ma tam powstać ponad 18 gigawatów "
             "mocy. To wielka szansa dla czystej energii, ale rodzi też praktyczny problem: jak serwisować setki "
             "turbin na otwartym morzu, skoro naprawę można zrobić tylko przy dobrej pogodzie, a każda godzina "
             "przestoju to stracony prąd? Mój program pokazuje, jak można to zaplanować.”")
    s += chapter("2. Krótkie przedstawienie aplikacji")
    s.append(P("Offshore Mentor to interaktywny symulator. Generuje usterki turbin i flotę statków, bierze pogodę "
               "losową albo prawdziwą z Bałtyku z lat 2023–2025, a potem układa harmonogram napraw: który statek płynie "
               "do której turbiny i kiedy. Pokazuje, ile to kosztuje i ile energii przepadło, porównuje szybki "
               "algorytm z rozwiązaniem optymalnym, symuluje wiele dni pracy floty, a w zakładce Mentor wyjaśnia, "
               "dlaczego część napraw się nie udała."))
    s += box("„Napisałem/-am aplikację Offshore Mentor, która symuluje planowanie napraw turbin na morskiej farmie "
             "wiatrowej. Program układa harmonogram tak, żeby zmieścić się w dobrej pogodzie, i liczy dwie rzeczy: "
             "koszt statków i wartość energii, której zepsute turbiny nie wyprodukowały. Potrafię porównać szybki "
             "algorytm z rozwiązaniem optymalnym i zasymulować kilkanaście dni pracy floty.”")

    s.append(CondPageBreak(90 * mm))
    s += chapter("3. Scenariusz pokazu na żywo — co kliknąć, co powiedzieć")
    steps = [
        ("Krok 1 — start symulacji",
         f"[Zostaw domyślne parametry: {DEFAULT_FAULTS} usterek, Hs 1,5 m, wiatr 15 m/s, pogoda losowa, cena "
         f"{PRICE} PLN/MWh. Kliknij „Start symulacji”.]",
         f"„Generuję {DEFAULT_FAULTS} usterek i okna pogodowe na 14 dni. Na górze widać sześć liczb: ile napraw "
         "zaplanowano, ile nie, koszt statków, utraconą energię, jej wartość i sumę kosztu ze stratą. Proszę "
         "zauważyć, że stracona energia kosztuje wielokrotnie więcej niż same statki.”"),
        ("Krok 2 — mapa i animacja",
         "[Wybierz turbinę z listy, potem kliknij „▶ Start animacji”.]",
         "„Wiatraki na mapie to turbiny z usterkami, a port bazowy to Ustka. Dla wybranej turbiny program liczy "
         "odległość i czas dopłynięcia. Każda naprawa to nie tylko praca na turbinie, ale też dojazd w obie "
         "strony.”"),
        ("Krok 3 — wykres Gantta i tabela",
         "[Przewiń do wykresu Gantta i najedź kursorem na belkę.]",
         "„To harmonogram na osi czasu: każda belka to jedna naprawa, kolor to statek. W jednym długim oknie "
         "pogodowym statek może zrobić kilka napraw po kolei.”"),
        ("Krok 4 — porównanie z rozwiązaniem optymalnym",
         "[Kliknij „Porównaj z rozwiązaniem optymalnym (PuLP)”. Poczekaj do kilkunastu sekund.]",
         "„Mój szybki algorytm bierze usterki po kolei i nie cofa decyzji. Solver matematyczny układa cały plan "
         "naraz: najpierw stara się naprawić jak najwięcej pilnych usterek, a potem zmniejszyć koszt razem ze "
         "stratą energii. Tu widać różnicę.”"),
        ("Krok 5 — symulacja wielodniowa",
         "[Przejdź do zakładki „Symulacja wielodniowa” i kliknij „Uruchom symulację wielodniową”.]",
         "„Usterki napływają codziennie. Czy flota nadąża, czy zaległości rosną? Mogę zmienić liczbę statków i "
         "sprawdzić, ile ich potrzeba.”"),
        ("Krok 6 — Mentor",
         "[Otwórz zakładkę „Mentor”. Wybierz „Dodaj jeden statek serwisowy do floty”, zgadnij wynik i kliknij "
         "„Sprawdź moją odpowiedź”.]",
         "„Program wyjaśnia, dlaczego naprawy się nie udały, i pozwala sprawdzić, co by było po zmianie. Czwarty "
         "statek kosztuje więcej, ale skraca przestoje — widać, czy to się opłaca.”"),
    ]
    for title, action, speech in steps:
        s.append(KeepTogether(section(title)[1:] + [P(action, ACTION)] + box(speech)))

    s += chapter("4. Mocne zakończenie prezentacji")
    s += box("„Ten projekt łączy trzy rzeczy: realny problem energetyki morskiej (SDG 7 — czysta energia), "
             "algorytmikę (heurystyki, programowanie całkowitoliczbowe, symulacje) i inżynierię oprogramowania "
             "(testy automatyczne, instalator, czytelny interfejs). Pokazuje, że dobre planowanie może zmniejszyć "
             "koszty farm wiatrowych i straty czystej energii.”", color=AMBER, fill="#FFF7E6")

    s += chapter("5. Trudne pytania jury i gotowe odpowiedzi")
    s += qa("Skąd biorą się dane?",
            "Usterki i flota są generowane (z ustalonym ziarnem losowości, więc wyniki da się powtórzyć). Pogodę "
            "można wybrać: losową albo prawdziwe dane godzinowe z Bałtyku z lat 2023–2025 (wysokość fali i wiatr, "
            "Open-Meteo, reanaliza ERA5, licencja CC BY 4.0).")
    s += qa("Jak liczycie utraconą energię?",
            "Godzina po godzinie od zgłoszenia usterki do końca naprawy: moc turbiny (8–15 MW) razy krzywa mocy "
            "przy wietrze w tej godzinie. Jeśli usterki nie zaplanowano, liczymy do końca horyzontu, więc to "
            "dolne oszacowanie.")
    s += qa(f"Skąd cena {PRICE} PLN/MWh?",
            "W pierwszej polskiej aukcji dla morskich farm (17 grudnia 2025) zwycięskie oferty miały od 476,88 do "
            "492,32 zł/MWh (źródło: Urząd Regulacji Energetyki). To gwarantowana cena wsparcia, nie notowanie "
            "giełdowe. Suwakiem można ją zmienić i od razu zobaczyć wpływ na wynik.")
    s += qa("Dlaczego heurystyka nie zawsze jest optymalna?",
            "Bo układa plan po jednej usterce i nie cofa decyzji. Jest za to bardzo szybka i radzi sobie z "
            f"setkami usterek, a solver ma limit {SOLVER_TIME_LIMIT_S:g} s i {SOLVER_MAX_FAULTS} usterek.")
    s += qa("Czy rozwiązanie „optymalne” jest naprawdę najlepsze?",
            f"Najlepsze w przyjętym modelu: solver może zaczynać operacje co {SOLVER_START_STEP_H} godziny (i tam, "
            "gdzie zaczyna je heurystyka). Przy trudniejszych danych może skończyć na limicie czasu — wtedy "
            "pokazuje najlepsze znalezione rozwiązanie, nigdy gorsze od heurystyki.")
    s += qa("Dlaczego symulacja wielodniowa nie używa solvera?",
            "Trzeba by go uruchamiać od nowa co symulowany dzień, a to za wolne dla pokazu na żywo.")
    s += qa("Co to jest Hs?",
            "Znacząca wysokość fali — średnia z jednej trzeciej najwyższych fal. To standardowa miara stanu morza; "
            "typowy bezpieczny próg dla statków serwisowych to Hs ≤ 1,5 m.")
    s += qa("Jak liczony jest koszt?",
            "Jedna stawka dobowa za każdy dzień, w którym statek pracował, bez względu na liczbę napraw. "
            "Operacja przechodząca przez północ to dwa dni.")
    s += qa("Czy załogi pracują bez przerwy?",
            "Nie. Jeden zespół pracuje najwyżej 12 godzin w każdych kolejnych 24 i ma 11 godzin nieprzerwanego "
            "odpoczynku: przerwa krótsza się nie liczy, więc dzień pracy z przerwami trwa najwyżej 13 godzin. "
            "W każdym tygodniu pracuje też najwyżej 48 godzin i ma 35 godzin wolnego bez przerwy. "
            "Statek z dwoma zespołami może pracować na zmiany całą dobę, ale najwyżej 96 godzin w tygodniu.")
    s += qa("Czy program działa bez internetu?",
            "Tak, poza tłem mapy. Pogoda z lat 2023–2025 jest zapisana w programie, a lokalny mentor AI (Ollama) po "
            "pobraniu działa na komputerze.")
    return s


def story_part2(data):
    s = part("II", "Słownik pojęć (z rysunkami)",
             "Każde pojęcie, które pojawia się w aplikacji lub może paść jako pytanie. Możesz potraktować tę "
             "część jako ściągawkę przed prezentacją.")
    s += chapter("6. Farma wiatrowa offshore i statki serwisowe (CTV)")
    s.append(P("<b>Morska farma wiatrowa</b> — zespół turbin zainstalowanych na morzu, gdzie wiatr jest silniejszy "
               "i stabilniejszy niż na lądzie. W aplikacji farma leży na Bałtyku, ok. 40 km na północ od Ustki. "
               "Turbiny mają różną moc: 8, 10, 12 albo 15 MW."))
    s.append(P("<b>CTV (Crew Transfer Vessel)</b> — statek przewożący ekipę i sprzęt z portu do turbiny. "
               "Domyślna flota to trzy statki:"))
    s += table(["Statek", "Prędkość", "Zespoły", "Koszt dobowy"],
               [["Baltic Hawk", "12 węzłów", "2", "45 000 PLN"], ["North Star", "10 węzłów", "1", "32 000 PLN"],
                ["Sea Falcon", "14 węzłów", "2", "58 000 PLN"]], [0.3, 0.22, 0.2, 0.28])
    s.append(P("Węzeł to 1 mila morska na godzinę, czyli ok. 1,852 km/h. Jeden zespół pracuje najwyżej 12 h w "
               "każdych 24 h i odpoczywa 11 h bez przerwy (w tygodniu: 48 h pracy i 35 h wolnego), więc North Star nie podejmie operacji dłuższej niż 12 h.", CAPTION))
    s.append(P("<b>Port bazowy</b> — wszystkie statki wypływają i wracają do Ustki (54,580°N, 16,860°E). Stąd "
               "liczona jest odległość i czas dojazdu."))

    s += chapter("7. Usterka, priorytet, okno pogodowe, progi")
    s.append(P("<b>Usterka</b> — zdarzenie serwisowe na konkretnej turbinie. Każda ma:"))
    s += table(["Pole", "Znaczenie"], [
        ["Usterka", "numer usterki, np. F001"], ["Turbina", "uszkodzona turbina, np. T001"],
        ["Godzina zgłoszenia", "liczona od startu symulacji [h]"], ["Czas naprawy", "praca na miejscu [h]"],
        ["Priorytet", "1 = najpilniejsze, 3 = najmniej pilne"], ["Moc turbiny", "[MW]"],
        ["Położenie", "współrzędne turbiny"]], [0.25, 0.75])
    s.append(P("<b>Okno pogodowe</b> — przedział czasu, w którym morze jest na tyle spokojne, że statek może "
               "bezpiecznie dopłynąć i pracować. Poza oknem operacji się nie planuje."))
    s += picture(fig_windows(), "Rys. 1 — Pierwsze 4 dni pogody losowej: operacje są dozwolone tylko w zielonych "
                 "oknach.", 0.9)
    s.append(P("Okno spełnia warunki, gdy jednocześnie wysokość fali Hs ≤ próg Hs oraz prędkość wiatru ≤ próg "
               "wiatru. Przy pogodzie rzeczywistej okna powstają z danych godzinowych, więc progi zmieniają ich "
               "długość i liczbę. Na wykresie „Pogoda i okna pogodowe” widać te okna i linie progów; dane pochodzą "
               "z modelu w siatce ok. 5 km, nie z boi. Przy pogodzie losowej wszystkie okna mają Hs do 1,4 m i wiatr do 14 m/s, więc "
               "podniesienie progów ponad domyślne nic nie zmienia."))

    s += chapter("8. Operacja, koszt, utracona energia")
    s.append(P("<b>Tranzyt</b> — czas płynięcia z portu do turbiny: odległość (wzór haversine) dzielona przez "
               "prędkość statku. <b>Pełna operacja</b> to tranzyt tam + naprawa + tranzyt z powrotem i musi "
               "zmieścić się w jednym oknie pogodowym. Po powrocie statek może zacząć następną, jeśli okno jeszcze "
               "trwa."))
    s += picture(fig_operation(), "Rys. 2 — Struktura czasowa pierwszej operacji z domyślnego planu.", 0.9)
    s.append(P("<b>Koszt</b> = liczba dni, w których statek pracował × jego stawka dobowa. Dwie naprawy jednego "
               "dnia to jedna dniówka, dlatego opłaca się je łączyć."))
    s.append(P("<b>Krzywa mocy</b> — turbina rusza przy ok. 3 m/s wiatru na piaście, pełną moc daje od 11,5 m/s, a "
               "powyżej 25 m/s się wyłącza. Do produkcji bierzemy wiatr z danych na 100 m i przeliczamy na wysokość piasty "
               "(ok. 140 m); w pogodzie losowej wiatr 10 m, który na piaście jest ok. 1,34 raza silniejszy (prawo potęgowe z wykładnikiem 0,11 dla otwartego morza; "
               "Hsu i in., 1994). Krzywa jest uproszczona: turbiny referencyjne 10 i 15 MW ruszają przy 3–4 m/s, "
               "pełną moc dają przy 10,6–11,4 m/s i wyłączają się przy 25 m/s (DTU, NREL)."))
    s.append(P("<b>Utracona energia [MWh]</b> — tyle, ile turbina wyprodukowałaby od zgłoszenia usterki do końca "
               "naprawy. <b>Strata energii [PLN]</b> — ta energia razy cena. <b>Koszt + strata</b> — pełny "
               "rachunek: statki plus niesprzedany prąd."))
    s.append(P("<b>Backlog</b> — usterki jeszcze nienaprawione. W symulacji wielodniowej rośnie, gdy przybywa "
               "więcej usterek, niż flota obsłuży."))
    s += picture(fig_backlog(), f"Rys. 3 — Symulacja wielodniowa ({DEFAULT_FAULTS} usterek w 14 dni, pogoda "
                 "losowa): przy zbyt małej flocie zaległości rosną.", 0.95)
    s.append(P("<b>KPI</b> (Key Performance Indicators) — kluczowe wskaźniki wyniku widoczne nad mapą."))

    s += chapter("9. Heurystyka zachłanna a rozwiązanie optymalne")
    s.append(P("<b>Heurystyka zachłanna</b> bierze usterki od najpilniejszej i każdej przydziela pierwsze okno, w "
               "którym któryś statek zdąży, wybierając ten, który skończy najwcześniej. Jest bardzo szybka, ale nie "
               "gwarantuje najlepszego wyniku."))
    s.append(P("<b>Solver MIP</b> (programowanie całkowitoliczbowe) zapisuje problem jako nierówności ze zmiennymi "
               "0/1 („ta operacja: tak czy nie”) i szuka najlepszego zestawu. Aplikacja używa biblioteki PuLP z "
               "darmowym solverem CBC."))
    s += picture(fig_comparison(data), f"Rys. 4 — Domyślny scenariusz ({DEFAULT_FAULTS} usterek, pogoda losowa, "
                 f"{PRICE} PLN/MWh). {comparison_caption(data)}")
    s += table(["Cecha", "Heurystyka", "Solver (MIP)"], [
        ["Szybkość", "ułamek sekundy", f"od kilku do kilkunastu sekund (limit obliczeń {SOLVER_TIME_LIMIT_S:g} s plus budowa modelu)"],
        ["Jakość", "dobra, ale nie zawsze najlepsza", "optimum w modelu lub najlepsze znalezione"],
        ["Limit usterek", "brak", f"do {SOLVER_MAX_FAULTS}"],
        ["Użycie", "obie zakładki i Mentor", "na żądanie w symulacji jednorazowej"]], [0.2, 0.34, 0.46])
    return s


def story_part3():
    s = part("III", "Instrukcja obsługi programu", "Od instalacji po każdą zakładkę.")
    s += chapter("10. Instalacja i uruchomienie")
    s += table(["Wymaganie", "Minimum"], [
        ["System", "Windows 10/11 (instalator); Linux i macOS — instalacja ręczna"],
        ["Python", "64-bitowy 3.11–3.14 (na Windows zainstaluje się sam)"],
        ["Internet", "przy instalacji; później tylko tło mapy"],
        ["Mentor AI (opcjonalnie)", "min. 8 GB RAM i kilka GB wolnego miejsca"]], [0.3, 0.7])
    s += section("Windows — instalacja jednym plikiem")
    s += bullets("Pobierz plik <b>instaluj.bat</b> (od nauczyciela lub ze strony projektu na GitHubie) i uruchom go.",
                 "Instalator pobierze program, doinstaluje Pythona i biblioteki, utworzy na pulpicie skrót "
                 "<b>OffShore Mentor</b> i uruchomi aplikację.",
                 "Następnym razem po prostu kliknij skrót. Aktualizacja: uruchom instaluj.bat jeszcze raz.")
    s += section("Mentor AI (opcjonalnie)")
    s.append(P("Przy pierwszym starcie program proponuje pobranie lokalnego mentora AI (Ollama i model językowy, "
               "kilka GB). <b>Po 30 sekundach bez odpowiedzi pobieranie rusza samo</b> — na limitowanym łączu "
               "naciśnij N. Model zależy od pamięci: od ok. 15 GB Bielik 11B, od 12 GB Bielik 4.5B, od 8 GB "
               "mniejszy model; poniżej 8 GB mentor AI jest pomijany. Aplikacja działa w pełni bez niego."))
    s += table(["Polecenie (w folderze programu)", "Co robi"], [
        ["uruchom.bat", "sprawdza biblioteki i uruchamia aplikację"],
        ["uruchom.bat bezai", "uruchamia bez przygotowywania mentora AI"],
        ["uruchom.bat ai", "ponownie proponuje pobranie mentora AI"]], [0.4, 0.6])
    s += section("Instalacja ręczna (dowolny system)")
    s += [P("python -m venv .venv", CODE), P("Aktywuj środowisko: .venv\\Scripts\\activate (Windows) lub source "
          ".venv/bin/activate (Linux/macOS), a potem:"), P("pip install -r requirements.txt", CODE),
          P("python -m streamlit run streamlit_app.py", CODE),
          P("Aplikacja otworzy się w przeglądarce pod adresem http://localhost:8501 (uruchom.bat wybierze inny "
            "port, jeśli ten jest zajęty).")]

    s += chapter("11. Panel parametrów")
    s.append(P("Na górze ekranu są trzy kolumny ustawień."))
    s += table(["Parametr", "Zakres", "Co robi"], [
        ["Liczba usterek (domyślnie " + str(DEFAULT_FAULTS) + ")", "10–80", "usterki w symulacji jednorazowej"],
        ["Próg Hs [m]", "0,5–3,0", "maksymalna wysokość fali"],
        ["Próg wiatru [m/s]", "5–20", "maksymalna prędkość wiatru"],
        ["Pogoda", "lista", "losowa albo rzeczywista z wybranego miesiąca 2023–2025"],
        ["Tryb wysoki kontrast", "tak/nie", "wyraźniejsza mapa na projektorze"],
        ["Szybkość animacji [kl/s]", "1–20", "tempo animacji statku"],
        [f"Cena energii [PLN/MWh] (domyślnie {PRICE})", "200–1000", "wycena utraconej energii"],
        ["Start symulacji", "przycisk", "układa plan i pokazuje wyniki"]], [0.34, 0.16, 0.5])
    s.append(P("Po zmianie usterek, progów lub pogody kliknij ponownie „Start symulacji”. Cena energii "
               "przelicza kwoty od razu (porównanie z solverem uruchom jeszcze raz).", NOTE))

    s += chapter("12. Zakładka „Symulacja jednorazowa”")
    s += section("12.1 Wskaźniki (KPI)")
    s += table(["Wskaźnik", "Znaczenie"], [
        ["Zaplanowane naprawy", "usterki z przydzielonym statkiem i terminem"],
        ["Niezaplanowane", "usterki, których nie udało się zmieścić"],
        ["Szac. koszt [PLN]", "dniówki wszystkich statków"],
        ["Utracona energia [MWh]", "prąd niewyprodukowany w czasie przestojów (14 dni)"],
        ["Strata energii [PLN]", "utracona energia × cena"],
        ["Koszt + strata [PLN]", "łączny rachunek"]], [0.35, 0.65])
    s += section("12.2 Mapa i animacja")
    s += bullets("Ikony wiatraków — turbiny z usterkami; ikona portu — Ustka; czerwony punkt — wybrana turbina.",
                 "Po wybraniu usterki z listy widać odległość, czas tranzytu i status pogodowy.",
                 "„▶ Start animacji” wysyła statek w rejs tam i z powrotem, „■ Stop animacji” go zatrzymuje.")
    s.append(CondPageBreak(90 * mm))
    s += section("12.3 Wykres Gantta i tabela")
    s += picture(fig_gantt(), "Rys. 5 — Wykres Gantta: oś X to czas [h], oś Y to usterka, kolor to statek.", 0.8)
    s.append(P("Najedź na belkę, żeby zobaczyć szczegóły. W tabeli pod wykresem usterki bez przydziału mają puste "
               "pola i notatkę „niezaplanowane (brak okna/zasobu)”."))
    s += section("12.4 Porównanie z rozwiązaniem optymalnym")
    s.append(P("Przycisk „Porównaj z rozwiązaniem optymalnym (PuLP)” pokazuje dla obu planów: koszt, liczbę "
               "niezaplanowanych, utraconą energię, stratę w PLN i sumę. Zielona strzałka oznacza, że solver wypadł "
               "lepiej. Wyższy koszt statków przy mniejszej sumie to normalne: więcej napraw kosztuje, ale ratuje "
               "prąd."))
    s += table(["Status", "Znaczenie"], [
        ["optimum dowiedzione", "najlepsze rozwiązanie w przyjętym modelu"],
        ["najlepsze znalezione (limit czasu)", "solver nie zdążył dowieść optimum"],
        ["brak wykonalnych kombinacji", "żadna operacja nie mieści się w oknach"]], [0.4, 0.6])
    s.append(P(f"Przycisk jest nieaktywny, gdy usterek jest więcej niż {SOLVER_MAX_FAULTS}.", NOTE))

    s += chapter("13. Zakładka „Symulacja wielodniowa”")
    s.append(P("Nowe usterki napływają w czasie, a plan jest przeliczany codziennie dla nierozwiązanego backlogu "
               "(tylko heurystyką)."))
    s += table(["Parametr", "Zakres", "Co robi"], [
        ["Liczba dni symulacji", "7–30", "długość horyzontu"],
        ["Liczba usterek (cały horyzont)", "20–300", "ile usterek napłynie"],
        ["Liczba statków w flocie", "1–6", "rozmiar floty"]], [0.4, 0.15, 0.45])
    s.append(P("Progi, pogoda i cena energii z górnego panelu obowiązują także tutaj. Wyniki: "
               "rozwiązane naprawy, backlog na koniec, koszt, utracona energia i jej wartość, wykresy backlogu, "
               "nowych i rozwiązanych usterek oraz kosztu skumulowanego, Gantt i dziennik dzień po dniu."))

    s += chapter("14. Zakładka „Mentor”")
    s.append(P("Części 14.1–14.3 działają po kliknięciu „Start symulacji” i analizują ostatni wynik. Zadania i quiz "
               "działają od razu."))
    s += section("14.1 Dlaczego niektóre naprawy się nie udały?")
    s += table(["Przyczyna", "Co oznacza", "Co może pomóc"], [
        ["brak okna pogodowego", "żadne okno nie spełnia progów", "inny okres; progi tylko w granicach BHP"],
        ["zgłoszona po ostatnim oknie", "usterka przyszła za późno", "dłuższy horyzont"],
        ["okna za krótkie", "dojazd, naprawa i powrót się nie mieszczą", "szybszy statek"],
        ["statki zajęte", "okno pasuje, ale flota pracuje lub odpoczywa", "dodatkowy statek"],
        ["za długa dla załogi", "operacja trwa dłużej niż dobowy czas pracy", "statek z dwoma zespołami"]], [0.3, 0.4, 0.3])
    s += section("14.2 Najpierw zgadnij, potem sprawdź")
    s.append(P("Wybierz zmianę (wyższy lub niższy próg Hs, wyższy próg wiatru, dodatkowy statek), zgadnij, czy "
               "liczba napraw wzrośnie, i sprawdź. Program naprawdę przelicza plan i pokazuje różnicę w naprawach, "
               "koszcie i energii. Pamiętaj: przy pogodzie losowej wyższe progi nic nie zmieniają — do tych "
               "eksperymentów wybierz miesiąc z pogodą rzeczywistą."))
    s += section("14.3 Zapytaj mentora AI")
    s.append(P("Jeśli mentor AI jest zainstalowany, możesz zadać pytanie o swoją symulację. Odpowiada krótkim "
               "wyjaśnieniem i pytaniem naprowadzającym. Lokalny model może odpowiadać 1–2 minuty i może się mylić — "
               "sprawdzaj liczby z ekranem. Gdy w odpowiedzi jest liczba, której nie ma w Twojej symulacji, "
               "program dopisuje ostrzeżenie; nie wyłapie jednak liczby użytej w złym znaczeniu. Lokalny model "
               "Bielik stworzyli SpeakLeash i ACK Cyfronet AGH (licencja Apache-2.0)."))
    s += box("Lokalna Ollama nie wysyła nic poza komputer. Jeśli ktoś skonfigurował usługę zewnętrzną (Hugging Face "
             "lub Claude), Twoje pytanie i liczby z symulacji trafiają do niej. Nie wpisuj imion, nazwisk ani innych "
             "danych osobowych.", title="Prywatność", color=AMBER, fill="#FFF7E6")
    s += section("14.4 Zadania z celem: wybierz flotę")
    s.append(P("Trzy zadania w stałym scenariuszu (40 usterek, 14 dni): wybierasz, ile statków każdego typu "
               "wynająć (0–2), a program sprawdza, czy spełniasz cel: dość napraw i nie za drogie statki."))
    s += table(["Zadanie", "Pogoda", "Cel"], [
        [t.title, t.weather or "losowa",
         f"≥ {t.min_planned} napraw, statki ≤ " + f"{t.max_rent_pln:,} PLN".replace(",", " ")] for t in TASKS],
        [0.42, 0.18, 0.4])
    s += section("14.5 Quiz: heurystyka i solver")
    s.append(P(f"{len(QUIZ)} pytań o to, czym różnią się obie metody planowania. Po sprawdzeniu program wyjaśnia "
               "odpowiedzi."))
    s.append(P("Na dole zakładki jest <b>Słowniczek</b> z najważniejszymi pojęciami."))

    s += chapter("15. Rozwiązywanie problemów")
    s += qa("Komunikat „No module named …”", "Uruchom program przez uruchom.bat — doinstaluje braki. Ręcznie: "
            "aktywuj .venv i wpisz „pip install -r requirements.txt”.")
    s += qa("Instalacja bibliotek się nie udaje", "Sprawdź internet i to, czy Python jest 64-bitowy w wersji "
            "3.11–3.14 (zalecany 3.12).")
    s += qa("Mapa ma szare lub białe tło", "Tło wymaga internetu. Sprawdź połączenie i odśwież stronę (F5).")
    s += qa("Wykres Gantta jest pusty", "Progi są za ostre dla wybranej pogody. Zwiększ je albo wybierz inny "
            "miesiąc.")
    s += qa("Przycisk porównania jest nieaktywny", f"Zmniejsz liczbę usterek do {SOLVER_MAX_FAULTS} lub mniej i "
            "kliknij „Start symulacji”.")
    s += qa("Porównanie trwa długo", "Na słabszym komputerze może potrwać kilkanaście sekund lub dłużej. Poczekaj "
            "albo zmniejsz liczbę usterek.")
    s += qa("Mentor AI jest wyłączony", "Uruchom „uruchom.bat ai”.")
    return s


def story_part4():
    s = part("IV", "Co dzieje się „pod maską”",
             "Dla ciekawskich i na wypadek technicznych pytań jury.")
    s += chapter("16. Architektura i algorytmy")
    s += picture(fig_modules(), "Rys. 6 — Mapa modułów aplikacji.")
    s.append(CondPageBreak(170 * mm))
    s += section("16.1 Algorytm zachłanny (planner/plan.py)")
    s += picture(fig_algorithm(), "Rys. 7 — Schemat algorytmu zachłannego.", 0.78)
    s += section("16.2 Solver optymalny (planner/optimizer.py)")
    s += bullets(f"Buduje wszystkie wykonalne operacje (usterka, okno, statek, godzina startu co {SOLVER_START_STEP_H} h) "
                 "i dodaje operacje z planu heurystyki.",
                 "Każda operacja to zmienna 0/1, a każdy dzień pracy statku to osobna zmienna z jego stawką.",
                 "Ograniczenia: statek nie może robić dwóch rzeczy naraz, jeden zespół ma najwyżej 12 h w 24 h i 11 h ciągłej przerwy "
                 "oraz 48 h pracy i 35 h wolnego w tygodniu (dwa zespoły: 96 h w tygodniu), "
                 "usterka dostaje najwyżej jeden przydział.",
                 "Najpierw maksymalizuje liczbę napraw ważoną pilnością (priorytet 1 = 3, 2 = 2, 3 = 1), potem "
                 "minimalizuje koszt statków razem z wartością utraconej energii.",
                 f"Limit: {SOLVER_TIME_LIMIT_S:g} s i {SOLVER_MAX_FAULTS} usterek. Gdy nie zdąży znaleźć nic lepszego, "
                 "oddaje plan heurystyki. Przy dużym modelu solver nie liczy wszystkiego naraz: zaczyna od planu heurystyki i poprawia go częściami (jeden statek, dwa statki, potem jeden tydzień).")
    s += section("16.3 Symulacja wielodniowa (planner/simulate.py)")
    s += bullets("Dzień po dniu dodaje do backlogu usterki zgłoszone tego dnia.",
                 "Planuje backlog heurystyką od bieżącej godziny; zajętość statków przechodzi na kolejne dni.",
                 "Zatwierdza naprawy zaczynające się dziś; późniejsze wracają do backlogu i mogą być przeplanowane.",
                 "Zapisuje dla każdego dnia: nowe i rozwiązane usterki, backlog i koszt.")
    s += chapter("17. Uproszczenia modelu — warto je znać")
    s += bullets("Załogi mają tylko limity godzin; nie ma nadgodzin, urlopów ani różnicy między dniem a nocą.",
                 "Przy dwóch zespołach program pilnuje tylko sumy 96 h w tygodniu; nie rozdziela pracy między zespoły "
                 "i nie sprawdza odpoczynku każdego z nich.",
                 "Stawka dobowa jest taka sama niezależnie od liczby przepracowanych godzin.",
                 "Cena energii jest stała przez cały horyzont; prawdziwa zmienia się co godzinę.",
                 "Przy pogodzie losowej wiatr poza oknami pogodowymi jest zmyślony (8–22 m/s), więc utracona energia "
                 "z tych godzin jest umowna. Pogoda rzeczywista tego problemu nie ma.",
                 "Pogoda z danych to wartość modelu dla obszaru ok. 5 km, nie pomiar z boi.",
                 "Strata dla niezaplanowanych usterek kończy się na końcu horyzontu, więc jest zaniżona.")
    s += chapter("18. Ściąga pojęć")
    s += table(["Pojęcie", "W jednym zdaniu"], [
        ["Usterka", "awaria turbiny z priorytetem i czasem naprawy"],
        ["Okno pogodowe", "czas, gdy fala i wiatr pozwalają pracować"],
        ["Hs", "znacząca wysokość fali [m]"], ["CTV", "statek serwisowy wożący ekipę na turbiny"],
        ["Tranzyt", "dojazd: odległość ÷ prędkość statku"],
        ["Operacja", "tranzyt + naprawa + powrót w jednym oknie"],
        ["MWh utracone", "energia niewyprodukowana w czasie przestoju"],
        ["Backlog", "usterki czekające na naprawę"],
        ["Heurystyka zachłanna", "szybki plan krok po kroku, bez gwarancji optimum"],
        ["Solver MIP", "metoda matematyczna szukająca najlepszego planu"],
        ["KPI", "kluczowe wskaźniki wyniku"],
        ["Rolling horizon", "planowanie dzień po dniu z bieżącą aktualizacją"]], [0.3, 0.7])
    s.append(P("Powodzenia na prezentacji! Nie musisz znać każdej liczby na pamięć — najważniejsze, żebyś "
               "rozumiał/-a, dlaczego program działa tak, jak działa, i potrafił/-a to opowiedzieć swoimi słowami.",
               _style("end", textColor=TEAL, alignment=TA_CENTER, spaceBefore=12)))
    return s


def _footer(canvas, doc):
    if doc.page == 1:
        return
    canvas.saveState()
    canvas.setStrokeColor(LINE)
    canvas.line(18 * mm, 15 * mm, A4[0] - 18 * mm, 15 * mm)
    canvas.setFont("D", 8.2)
    canvas.setFillColor(GRAY)
    canvas.drawString(18 * mm, 10 * mm, "Offshore Mentor — Podręcznik ucznia")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Strona {doc.page}")
    canvas.restoreState()


def build(out: Path = OUT) -> Path:
    doc = SimpleDocTemplate(
        str(out), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=20 * mm,
        title="Offshore Mentor — Podręcznik ucznia", author="Offshore Mentor", lang="pl-PL",
        keywords=f"odcisk-{fingerprint(ROOT)}",
    )
    story = story_intro() + story_part1() + story_part2(comparison_data()) + story_part3() + story_part4()
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return out


if __name__ == "__main__":
    print(f"Zapisano {build(Path(sys.argv[1]) if len(sys.argv) > 1 else OUT)}")
