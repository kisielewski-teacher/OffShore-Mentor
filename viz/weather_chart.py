"""Wykres pogody z zaznaczonymi oknami: uczeń widzi, skąd się biorą."""
from typing import List, Optional

import altair as alt
import pandas as pd

from planner.plan import Window

_WINDOW_LABEL = "Okno pogodowe"


def weather_charts(
    windows: List[Window],
    horizon_h: int,
    hs_thr: float,
    wind_thr: float,
    hours: Optional[pd.DataFrame] = None,
):
    """Lista wykresów jeden pod drugim. Zielone pasy = okna; z danymi godzinowymi (hs_m, wind_ms od godziny 0)
    także przebieg fali i wiatru z linią progu."""
    x = alt.X("start:Q", title="Godzina od startu symulacji", scale=alt.Scale(domain=[0, horizon_h]))
    bands = pd.DataFrame(
        [{"start": w.start, "end": w.end, "rodzaj": _WINDOW_LABEL} for w in windows],
        columns=["start", "end", "rodzaj"],
    )
    shade = (
        alt.Chart(bands)
        .mark_rect(opacity=0.25)
        .encode(
            x=x,
            x2="end:Q",
            color=alt.Color("rodzaj:N", title=None, scale=alt.Scale(range=["#16A34A"]), legend=alt.Legend(orient="bottom")),
            tooltip=[alt.Tooltip("start:Q", title="Od [h]"), alt.Tooltip("end:Q", title="Do [h]")],
        )
    )
    if hours is None:
        return [shade.properties(height=160)]

    data = hours.iloc[:horizon_h].reset_index(drop=True)
    data = data.assign(start=data.index)

    def panel(column: str, title: str, limit: float):
        line = alt.Chart(data).mark_line().encode(x=x, y=alt.Y(f"{column}:Q", title=title))
        rule = alt.Chart(pd.DataFrame({"prog": [limit]})).mark_rule(strokeDash=[6, 4], color="#B91C1C").encode(y="prog:Q")
        return alt.layer(shade, line, rule).properties(height=180)

    return [panel("hs_m", "Hs [m]", hs_thr), panel("wind_ms", "Wiatr [m/s]", wind_thr)]
