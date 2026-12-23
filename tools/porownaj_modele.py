"""Porównanie modeli mentora AI: te same sytuacje, czas odpowiedzi i kontrola liczb.

    python tools/porownaj_modele.py NAZWA_MODELU [...] [--powtorzen N] [--wynik plik.json]

Wymaga działającej Ollamy z pobranymi modelami. Kontrola liczb wyłapuje tylko wartości,
których nie ma w symulacji; sens zdań trzeba przeczytać samemu (opcja --wynik).
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from planner.ai_mentor import SimulationSummary, ask_ai_mentor, unsupported_numbers  # noqa: E402
from planner.mentor import diagnose_unplanned, summarize_reasons  # noqa: E402
from planner.plan import (  # noqa: E402
    gen_faults, gen_vessels, gen_windows, plan_repairs, total_lost_energy_mwh,
)

SCENARIOS = [  # (usterek, statków, ziarno, pytanie ucznia)
    (40, 3, 42, "Dlaczego tyle napraw się nie udało?"),
    (30, 2, 7, "Ile nas kosztują przestoje turbin?"),
    (20, 1, 3, "Co zmienić, żeby naprawić więcej turbin?"),
]


def build_summary(n_faults: int, n_vessels: int, seed: int) -> SimulationSummary:
    horizon = 14 * 24
    faults = gen_faults(n_faults, seed=seed, arrival_horizon_h=horizon)
    vessels = gen_vessels()[:n_vessels]
    windows = gen_windows(horizon_days=14, seed=seed)
    schedule, cost = plan_repairs(faults, windows, vessels, hs_thr=1.5, wind_thr=15.0)
    planned = sum(r["start"] is not None for r in schedule)
    by_id = {f.fault_id: f for f in faults}
    reasons = summarize_reasons([
        diagnose_unplanned(by_id[r["fault_id"]], windows, vessels, 1.5, 15.0)
        for r in schedule if r["start"] is None
    ])
    lost = total_lost_energy_mwh(faults, schedule, horizon)
    unplanned_ids = {r["fault_id"] for r in schedule if r["start"] is None}
    lost_unplanned = total_lost_energy_mwh([by_id[i] for i in unplanned_ids], schedule, horizon)
    return SimulationSummary(
        lost_unplanned_mwh=lost_unplanned,
        n_faults=n_faults, planned=planned, unplanned=n_faults - planned,
        cost_pln=cost, lost_mwh=lost, lost_pln=lost * 500.0,
        hs_thr=1.5, wind_thr=15.0, n_vessels=n_vessels, weather="Losowa (syntetyczna)", reasons=reasons,
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("modele", nargs="+")
    ap.add_argument("--powtorzen", type=int, default=2)
    ap.add_argument("--wynik", help="zapisz pełne odpowiedzi do pliku JSON")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    rows = []
    for model in args.modele:
        os.environ["OLLAMA_MODEL"] = model
        for n_faults, n_vessels, seed, question in SCENARIOS:
            summary = build_summary(n_faults, n_vessels, seed)
            for _ in range(args.powtorzen):
                started = time.monotonic()
                answer = ask_ai_mentor(summary, question, provider="ollama")
                seconds = round(time.monotonic() - started)
                body = answer.split("\n\n⚠️")[0]
                wrong = unsupported_numbers(body, summary.to_text(), question)
                rows.append({"model": model, "pytanie": question, "dane": summary.to_text(),
                             "odpowiedz": body, "sekundy": seconds, "obce_liczby": wrong})
                print(f"{model} | {question} | {seconds} s | obce liczby: {wrong or 'brak'}", flush=True)
        mine = [r for r in rows if r["model"] == model]
        print(f"== {model}: średnio {sum(r['sekundy'] for r in mine) / len(mine):.0f} s, "
              f"odpowiedzi z obcymi liczbami: {sum(bool(r['obce_liczby']) for r in mine)}/{len(mine)}")
    if args.wynik:
        Path(args.wynik).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
