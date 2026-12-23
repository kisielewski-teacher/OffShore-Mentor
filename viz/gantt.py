import altair as alt
import pandas as pd

from planner.formatting import COLUMN_LABELS


def gantt_chart(df: pd.DataFrame):
    """
    Tworzy wykres Gantta na podstawie DataFrame z harmonogramem.
    Wymagane kolumny:
    - start
    - end
    - fault_id
    - vessel_name
    """

    # Filtrujemy tylko zaplanowane zadania
    df_plot = df[df["start"].notna()].copy()

    if df_plot.empty:
        return None

    chart = (
        alt.Chart(df_plot)
        .mark_bar()
        .encode(
            x=alt.X("start:Q", title="Godzina startu"),
            x2="end:Q",
            y=alt.Y("fault_id:N", title="Usterka", sort=None),
            color=alt.Color("vessel_name:N", title="Statek"),
            tooltip=[
                alt.Tooltip(field, title=COLUMN_LABELS[field])
                for field in ("fault_id", "turbine_id", "vessel_name", "start", "end", "priority")
            ]
            + [alt.Tooltip("cost_pln:Q", title=COLUMN_LABELS["cost_pln"], format=",.0f")],
        )
        .properties(height=450)
    )

    return chart
