import math
import time
import pandas as pd
import streamlit as st
import altair as alt
import pydeck as pdk
import logging
import os
from logging.handlers import RotatingFileHandler

from planner.plan import plan_repairs, haversine, transit_time_km, gen_faults, gen_windows, gen_vessels, synthetic_wind, total_lost_energy_mwh, DEFAULT_ENERGY_PRICE_PLN_MWH
from planner.ai_mentor import SimulationSummary, ai_available, ask_ai_mentor, model_credit
from planner.mentor import (
    EXPERIMENTS, FLEET_MAX_PER_TYPE, QUIZ, TASK_DAYS, TASK_FAULTS, TASK_HS_M, TASK_WIND_MS, TASKS,
    diagnose_unplanned, evaluate_task, run_experiment, summarize_reasons,
)
from planner.formatting import COLUMN_LABELS, VEGA_LOCALE, pl_cell, pl_g, pl_number
from planner.paths import log_path
from planner.weather import available_scenarios, load_weather, wind_from_weather, windows_from_weather
from planner.optimizer import solve_optimal_schedule, SOLVER_MAX_FAULTS
from planner.simulate import run_rolling_simulation, snapshots_to_dataframe
from modules import visual
from viz.gantt import gantt_chart
from viz.weather_chart import weather_charts
from planner.mapview import fit_view

CHART_USERMETA = {"embedOptions": {"formatLocale": VEGA_LOCALE}}


def polish_numbers(chart):
    """Polski zapis liczb: usermeta czyta Streamlit < 1.60, config.locale (w specyfikacji) nowszy."""
    return chart.configure(locale={"number": VEGA_LOCALE}).properties(usermeta=CHART_USERMETA)

def show_table(df):
    """Tabela z polskimi nagłówkami, polskim zapisem liczb i „—” zamiast „None”."""
    st.dataframe(df.rename(columns=COLUMN_LABELS).style.format(pl_cell), placeholder="—")


def tip(field, fmt=None):
    """Dymek wykresu z polską nazwą pola."""
    if fmt:
        return alt.Tooltip(f"{field}:Q", title=COLUMN_LABELS[field], format=fmt)
    return alt.Tooltip(field, title=COLUMN_LABELS[field])


# --- logging setup --------------------------------------------------
log_file = log_path(os.path.dirname(__file__), "animation.log")
logger = logging.getLogger("offshore_app")
logger.setLevel(logging.DEBUG)
if not logger.handlers:
    fh = RotatingFileHandler(log_file, maxBytes=2_000_000, backupCount=3, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    fh.setFormatter(fmt)
    logger.addHandler(fh)
    sh = logging.StreamHandler()
    sh.setLevel(logging.INFO)
    sh.setFormatter(fmt)
    logger.addHandler(sh)
logger.debug("Logger initialized, log_file=%s", log_file)
try:
    assets_icon = os.path.join(os.path.dirname(__file__), "assets", "icons.png")
    assets_exists = os.path.exists(assets_icon)
    assets_size = os.path.getsize(assets_icon) if assets_exists else None
    logger.info("Asset icon path: %s exists=%s size=%s", assets_icon, assets_exists, assets_size)
    logger.info("Expected public icon path served by Streamlit: %s", "/assets/icons.png")
except Exception:
    logger.exception("Failed to stat assets/icons.png")

# --------------------------------------------------------------------

# Optional autorefresh support (third-party). Graceful fallback if missing.
try:
    from streamlit_autorefresh import st_autorefresh  # type: ignore
    _HAS_ST_AUTOREFRESH = True
except Exception:
    st_autorefresh = None
    _HAS_ST_AUTOREFRESH = False


def trigger_client_rerun(delay_ms: int = 1000) -> None:
    js = f"""
    <script>
    setTimeout(function(){{
        try {{
            const p = new URLSearchParams(window.location.search);
            p.set('_r', '{int(time.time()*1000)}');
            const newUrl = window.location.pathname + '?' + p.toString();
            try {{ if (window.top && window.top !== window) {{ window.top.location.href = newUrl; return; }} }} catch(e){{}}
            try {{ if (window.parent && window.parent !== window) {{ window.parent.location.href = newUrl; return; }} }} catch(e){{}}
            window.location.href = newUrl;
        }} catch (e) {{ /* ignore */ }}
    }},{delay_ms});
    </script>
    """
    try:
        st.components.v1.html(js, height=1)
        st.session_state._client_rerun_injected = True
        st.session_state._client_rerun_injected_ts = int(time.time() * 1000)
        logger.info("Injected client rerun HTML (delay_ms=%s)", delay_ms)
    except Exception:
        logger.exception("Client rerun injection failed, falling back to do_rerun")
        do_rerun()


def do_rerun():
    if hasattr(st, "experimental_rerun"):
        try:
            st.experimental_rerun()
            return
        except Exception:
            pass

    for mod in (
        "streamlit.script_runner",
        "streamlit.runtime.scriptrunner",
        "streamlit.scriptrunner",
    ):
        try:
            m = __import__(mod, fromlist=["RerunException"])  # type: ignore
            RerunException = getattr(m, "RerunException", None)
            if RerunException is not None:
                raise RerunException()
        except Exception:
            pass

    try:
        try:
            st.query_params = {"_rerun": int(time.time())}
        except Exception:
            params = dict(st.query_params) if hasattr(st, "query_params") else {}
            params["_rerun"] = int(time.time())
            try:
                st.query_params = params
            except Exception:
                pass
    except Exception:
        return


st.set_page_config(page_title="Offshore Mentor", page_icon="⚓", layout="wide")

st.markdown(
    """
    <style>
    @keyframes omFadeInUp {
        from { opacity: 0; transform: translateY(8px); }
        to { opacity: 1; transform: translateY(0); }
    }
    @keyframes omGradientShift {
        0%, 100% { background-position: 0% 50%; }
        50% { background-position: 100% 50%; }
    }

    .om-hero {
        background: linear-gradient(120deg, #ECFDF9, #EAF4FE, #ECFDF9);
        background-size: 200% 200%;
        border: 1px solid #BFE9E1;
        border-radius: 16px;
        padding: 1.6rem 2rem;
        margin-bottom: 1.2rem;
        box-shadow: 0 4px 16px rgba(15, 23, 42, 0.06);
        animation: omFadeInUp 0.5s ease-out, omGradientShift 10s ease-in-out infinite;
    }
    .om-hero h1 {
        margin: 0 0 0.4rem 0;
        font-size: 1.9rem;
        font-weight: 700;
        letter-spacing: 0.2px;
        color: #0F2A3D;
    }
    .om-hero p {
        margin: 0;
        color: #52667A;
        font-size: 0.98rem;
        max-width: 900px;
    }
    .om-badge-row { margin-top: 0.8rem; display: flex; gap: 0.5rem; flex-wrap: wrap; }
    .om-badge {
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
        padding: 0.22rem 0.7rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        letter-spacing: 0.2px;
    }
    .om-badge-teal { background: #E6FFFB; color: #0D9488; border: 1px solid #99E6DA; }
    .om-badge-amber { background: #FFF7E6; color: #B45309; border: 1px solid #FCD9A0; }
    .om-badge-coral { background: #FEF2F2; color: #B91C1C; border: 1px solid #FBC5C5; }

    h3 { position: relative; padding-left: 0.7rem; border-left: 3px solid #0D9488; }

    div[data-testid="stMetric"] {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 0.9rem 1.1rem 0.7rem 1.1rem;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.06);
        transition: transform 0.18s ease, box-shadow 0.18s ease;
        animation: omFadeInUp 0.4s ease-out backwards;
    }
    div[data-testid="stMetric"]:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 20px rgba(13, 148, 136, 0.15);
    }
    div[data-testid="stMetricLabel"] { color: #64748B !important; }
    div[data-testid="stMetricValue"] { color: #0F2A3D !important; }

    /* Rozłożone w czasie pojawianie się kart KPI ułożonych w st.columns(3) */
    div[data-testid="column"]:nth-of-type(1) div[data-testid="stMetric"] { animation-delay: 0s; }
    div[data-testid="column"]:nth-of-type(2) div[data-testid="stMetric"] { animation-delay: 0.08s; }
    div[data-testid="column"]:nth-of-type(3) div[data-testid="stMetric"] { animation-delay: 0.16s; }

    /* Płynne pojawianie się zawartości przy przełączaniu zakładek */
    [data-testid="stTabs"] [role="tabpanel"] { animation: omFadeInUp 0.35s ease-out; }

    div.stButton > button {
        /* oba kolory dają z białym napisem kontrast co najmniej 4,5 : 1 (WCAG AA) */
        background: linear-gradient(135deg, #0F766E 0%, #115E59 100%);
        color: #FFFFFF;
        min-height: 44px;
        font-weight: 700;
        border: none;
        border-radius: 999px;
        padding: 0.5rem 1.4rem;
        transition: transform 0.15s ease, box-shadow 0.15s ease, filter 0.15s ease;
        box-shadow: 0 4px 14px rgba(13, 148, 136, 0.25);
    }
    div.stButton > button:hover {
        transform: translateY(-1px);
        filter: brightness(1.06);
        box-shadow: 0 6px 18px rgba(13, 148, 136, 0.35);
    }
    /* cele dotykowe co najmniej 44 px: odpowiedzi i listy wyboru */
    div[data-testid="stRadio"] [data-testid="stRadioOption"] { min-height: 44px; min-width: 44px; align-items: center; }
    div[data-testid="stSelectbox"] [role="group"] { min-height: 44px; }
    div[data-testid="stSelectbox"] [role="group"] button { min-height: 44px; min-width: 44px; }

    /* odnośniki przy nagłówkach czytnik ogłasza po angielsku („Link to heading”) */
    [data-testid="stMain"] [data-testid="stHeadingWithActionElements"] a { display: none; }

    /* widoczny fokus przy obsłudze klawiaturą */
    div.stButton > button:focus-visible { outline: 3px solid #0F172A; outline-offset: 2px; }

    div.stButton > button:disabled {
        background: #E2E8F0;
        color: #94A3B8;
        box-shadow: none;
    }

    .stTabs [role="tablist"] { gap: 0.4rem; border-bottom: 1px solid #E2E8F0; }
    .stTabs [data-testid="stTab"] {
        font-weight: 600;
        font-size: 0.95rem;
        color: #64748B;
        padding: 0.6rem 1.1rem;
    }
    .stTabs [aria-selected="true"] {
        color: #0D9488 !important;
        border-bottom: 2px solid #0D9488 !important;
    }

    hr {
        border: none;
        height: 1px;
        background: linear-gradient(90deg, rgba(13, 148, 136, 0) 0%, rgba(13, 148, 136, 0.35) 50%, rgba(13, 148, 136, 0) 100%);
        margin: 1.1rem 0;
    }
    </style>

    <div class="om-hero">
      <h1>⚓ Offshore Mentor</h1>
      <p>Symulator planowania serwisowania morskich farm wiatrowych offshore – okna pogodowe, priorytety usterek,
      czas tranzytu statków i koszty operacji, z porównaniem do rozwiązania optymalnego oraz symulacją wielodniową.</p>
      <div class="om-badge-row">
        <span class="om-badge om-badge-teal">🌊 Bałtyk</span>
        <span class="om-badge om-badge-teal">🚢 Flota CTV</span>
        <span class="om-badge om-badge-amber">⚙️ Solver optymalny (PuLP)</span>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Init session state for animation ---
if "anim_running" not in st.session_state:
    st.session_state.anim_running = False
if "anim_frame" not in st.session_state:
    st.session_state.anim_frame = 0
if "sim_data" not in st.session_state:
    st.session_state.sim_data = None

# --- Panel parametrów ---
col1, col2, col3 = st.columns(3)
with col1:
    n_faults = st.slider("Liczba usterek", 10, 80, 40)
    # select_slider zamiast slider: zwykły suwak pokazuje ułamki tylko z kropką
    hs_thr = st.select_slider("Próg Hs [m]", [round(0.5 + 0.1 * i, 1) for i in range(26)], value=1.5, format_func=pl_g)
with col2:
    wind_thr = st.select_slider("Próg wiatru [m/s]", [5.0 + 0.5 * i for i in range(31)], value=15.0, format_func=pl_g)
    _weather_df = load_weather()
    _scenarios = available_scenarios(_weather_df)
    weather_choice = st.selectbox(
        "Pogoda",
        ["Losowa (syntetyczna)"] + [f"Rzeczywista: {k}" for k in _scenarios],
        help="Rzeczywiste dane godzinowe Hs i wiatru z Bałtyku (2023–2025, Open-Meteo/ERA5, CC BY 4.0). "
        "Okna pogodowe powstają z godzin poniżej ustawionych progów.",
    )
with col3:
    hi_contrast = st.checkbox("Tryb wysoki kontrast", value=True)
    anim_speed = st.slider("Szybkość animacji [kl/s]", 1, 20, 8)
    energy_price = st.slider(
        "Cena energii [PLN/MWh]", 200, 1000, int(DEFAULT_ENERGY_PRICE_PLN_MWH), 10,
        help="Po tej cenie liczona jest wartość utraconej energii. Domyślne 500 zł to zaokrąglenie z pierwszej "
             "polskiej aukcji offshore (URE, grudzień 2025: 477–492 zł/MWh).",
    )
    run_sim = st.button("Start symulacji")



def make_windows(horizon_days: int, seed: int = 42, choice=None, hs=None, wind=None):
    """Okna pogodowe: syntetyczne albo z realnych danych wybranego miesiąca."""
    choice = weather_choice if choice is None else choice
    hs = hs_thr if hs is None else hs
    wind = wind_thr if wind is None else wind
    if choice.startswith("Rzeczywista: "):
        start_h = _scenarios[choice.removeprefix("Rzeczywista: ")]
        return windows_from_weather(_weather_df, start_h, horizon_days, hs, wind)
    return gen_windows(horizon_days=horizon_days, seed=seed, hs_thr=hs, wind_thr=wind)


def make_wind(horizon_days: int, seed: int = 42):
    """Godzinowy wiatr 10 m do liczenia produkcji, zgodny z wybraną pogodą."""
    if weather_choice.startswith("Rzeczywista: "):
        start_h = _scenarios[weather_choice.removeprefix("Rzeczywista: ")]
        return wind_from_weather(_weather_df, start_h, horizon_days)
    # wiatr nie zależy od progów, więc liczony jest z okien przy progach domyślnych
    return synthetic_wind(gen_windows(horizon_days, seed), horizon_days * 24, seed=seed)


st.markdown("---")

tab1, tab2, tab3 = st.tabs(["Symulacja jednorazowa", "Symulacja wielodniowa", "🎓 Mentor"])

with tab1:
    # --- Symulacja ---
    if run_sim:
        with st.spinner("🌊 Generuję usterki, okna pogodowe i harmonogram..."):
            faults = gen_faults(n_faults)
            windows = make_windows(14)
            vessels = gen_vessels()
            logger.info("Simulation started: n_faults=%s, hs_thr=%s, wind_thr=%s", n_faults, hs_thr, wind_thr)

            schedule, tot_cost = plan_repairs(
                faults,
                windows,
                vessels,
                hs_thr=hs_thr,
                wind_thr=wind_thr,
            )
            df = pd.DataFrame(schedule)
        st.session_state.sim_data = (faults, windows, vessels, df, tot_cost)
        st.session_state.sim_params = {
            "hs_thr": hs_thr, "wind_thr": wind_thr,
            "weather": weather_choice,
            "wind_series": make_wind(14),
        }
        st.session_state.optimal_data = None
        st.session_state.mentor_result = None
        st.session_state.ai_answer = None

    # If simulation already stored in session state, use it so animation survives reruns
    if st.session_state.sim_data is not None:
        faults, windows, vessels, df, tot_cost = st.session_state.sim_data
        logger.info("Loaded simulation from session_state: faults=%s, windows=%s, vessels=%s", len(faults), len(windows), len(vessels))

        # KPI
        st.subheader("📊 KPI – Kluczowe wskaźniki")
        planned = int(df["start"].notna().sum())
        unplanned = int(df["start"].isna().sum())
        wind_series = st.session_state.sim_params["wind_series"]
        lost_mwh = total_lost_energy_mwh(
            faults, df.to_dict("records"), 14 * 24, wind_series
        )
        lost_pln = lost_mwh * energy_price
        col_k1, col_k2, col_k3 = st.columns(3)
        col_k4, col_k5, col_k6 = st.columns(3)
        col_k1.metric("Zaplanowane naprawy", planned)
        col_k2.metric("Niezaplanowane", unplanned)
        col_k3.metric(
            "Szac. koszt [PLN]", pl_number(tot_cost),
            help="Jedna stawka dobowa za każdy dzień pracy statku, bez względu na liczbę napraw.",
        )
        col_k4.metric(
            "Utracona energia [MWh]",
            pl_number(lost_mwh),
            help="Suma po godzinach przestoju (od zgłoszenia do końca naprawy): moc turbiny "
            "(8–15 MW) × krzywa mocy przy wietrze w tej godzinie. Usterki niezaplanowane "
            "liczone do końca horyzontu.",
        )
        col_k5.metric(
            "Strata energii [PLN]", pl_number(lost_pln),
            help="Utracona energia × cena energii z suwaka.",
        )
        col_k6.metric("Koszt + strata [PLN]", pl_number(tot_cost + lost_pln))

        st.markdown("---")

        # Pogoda i okna
        st.subheader("🌊 Pogoda i okna pogodowe")
        sim = st.session_state.sim_params
        hours = None
        if sim["weather"].startswith("Rzeczywista: "):
            start_h = _scenarios[sim["weather"].removeprefix("Rzeczywista: ")]
            hours = _weather_df.iloc[start_h : start_h + 14 * 24]
        for panel in weather_charts(windows, 14 * 24, sim["hs_thr"], sim["wind_thr"], hours):
            st.altair_chart(polish_numbers(panel), width="stretch")
        if hours is None:
            st.caption("Pogoda losowa: zielone pasy to okna, w których statek może pracować. Przebieg fali i wiatru zobaczysz po wyborze pogody rzeczywistej.")
        else:
            st.caption(
                "Okno powstaje, gdy fala (Hs) i wiatr na 10 m są jednocześnie poniżej progów (czerwone linie). "
                "Dane: [Weather data by Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0), reanaliza ERA5. "
                "To wartości z modelu w siatce ok. 5 km, nie z boi na morzu."
            )

        st.markdown("---")

        # Mapa turbin i portu
        st.subheader("🗺️ Mapa turbin i portu bazowego")
        port_lat = 54.580
        port_lon = 16.860

        df_map = pd.DataFrame(
            [
                {
                    "lat": f.lat,
                    "lon": f.lon,
                    "fault_id": f.fault_id,
                    "turbine_id": f.turbine_id,
                    "priority": f.priority,
                    "type": "turbina",
                }
                for f in faults
            ]
        )
        df_port = pd.DataFrame(
            [
                {
                    "lat": port_lat,
                    "lon": port_lon,
                    "fault_id": "PORT",
                    "turbine_id": "Port Ustka",
                    "priority": 0,
                    "type": "port",
                }
            ]
        )

        # Wybór turbiny → zaznaczenie na mapie (highlight)
        selected_fault = st.selectbox(
            "Wybierz turbinę do trasy port → turbina:", df_map["fault_id"].tolist()
        )

        try:
            selected_df = df_map[df_map["fault_id"] == selected_fault]
        except Exception:
            selected_df = pd.DataFrame(columns=df_map.columns)


        # Styl mapy i kolory (jasne tło)
        map_style_value = "light"
        turbine_color = [0, 200, 255] if hi_contrast else [0, 120, 255]
        port_color = [255, 200, 0] if hi_contrast else [255, 160, 0]
        line_width = 6 if hi_contrast else 4
        # Use pixel units for scatterplot radii so points remain visible at map zooms
        turbine_radius = 8 if hi_contrast else 6
        port_radius = 10 if hi_contrast else 8

        # Coerce lat/lon to floats and log diagnostics to help visibility issues
        try:
            df_map["lat"] = df_map["lat"].astype(float)
            df_map["lon"] = df_map["lon"].astype(float)
            df_port["lat"] = df_port["lat"].astype(float)
            df_port["lon"] = df_port["lon"].astype(float)
            logger.info("df_map dtypes: %s", df_map.dtypes.to_dict())
            logger.info(
                "df_map lat range: %s - %s, lon range: %s - %s, count=%s",
                df_map["lat"].min(),
                df_map["lat"].max(),
                df_map["lon"].min(),
                df_map["lon"].max(),
                len(df_map),
            )
        except Exception:
            logger.exception("Failed to coerce df_map/df_port lat/lon to float")

        # Warstwy pydeck
        turbine_layer = pdk.Layer(
            "ScatterplotLayer",
            data=df_map,
            get_position="[lon, lat]",
            get_color=turbine_color,
            get_radius=turbine_radius,
            radius_units=pdk.types.String("pixels"),
            radius_min_pixels=2,
            pickable=True,
        )
        port_layer = pdk.Layer(
            "ScatterplotLayer",
            data=df_port,
            get_position="[lon, lat]",
            get_color=port_color,
            get_radius=port_radius,
            radius_units=pdk.types.String("pixels"),
            radius_min_pixels=2,
            pickable=True,
        )

        # Ikony: pydeck czyta plik lokalnie i koduje do base64 przed wysłaniem do przeglądarki.
        atlas_uri = visual._get_icon_atlas_url()
        if atlas_uri:
            try:
                icon_mapping = visual._get_icon_mapping()
                df_map_icons = df_map.copy()
                df_map_icons["icon"] = "wind"
                df_port_icons = df_port.copy()
                df_port_icons["icon"] = "port" if "port" in icon_mapping else "wind"
                turbine_layer = pdk.Layer(
                    "IconLayer",
                    data=df_map_icons,
                    get_icon="icon",
                    get_position="[lon, lat]",
                    icon_atlas=atlas_uri,
                    icon_mapping=icon_mapping,
                    size_scale=1,
                    get_size=36,
                    pickable=True,
                )
                port_layer = pdk.Layer(
                    "IconLayer",
                    data=df_port_icons,
                    get_icon="icon",
                    get_position="[lon, lat]",
                    icon_atlas=atlas_uri,
                    icon_mapping=icon_mapping,
                    size_scale=1,
                    get_size=42,
                    pickable=True,
                )
            except Exception:
                logger.exception("IconLayer dla mapy statycznej nie powiódł się – fallback do ScatterplotLayer")


        view_state = pdk.ViewState(
            **fit_view([*df_map["lat"], *df_port["lat"]], [*df_map["lon"], *df_port["lon"]]),
            pitch=0,
        )
        deck = pdk.Deck(
            layers=[turbine_layer, port_layer],
            initial_view_state=view_state,
            tooltip={"text": "{turbine_id}"},
            map_style=map_style_value,
        )
        # Dodajemy warstwę podświetlenia wybranej turbiny (nakładka)
        try:
            # półprzezroczyste, żeby ikona zaznaczonej turbiny była widoczna pod spodem
            highlight_color = [255, 80, 80, 110] if hi_contrast else [255, 60, 60, 110]
            highlight_radius = max(turbine_radius * 2, turbine_radius + 4)
            selected_layer = pdk.Layer(
                "ScatterplotLayer",
                data=selected_df,
                get_position="[lon, lat]",
                get_color=highlight_color,
                get_radius=highlight_radius,
                radius_units=pdk.types.String("pixels"),
                pickable=False,
            )
            # Umieszczamy warstwę zaznaczenia jako ostatnią (na wierzchu)
            deck.layers.append(selected_layer)
        except Exception:
            logger.exception("Failed to create selected highlight layer")

        st.pydeck_chart(deck, alt="Turbiny na Bałtyku i port bazowy w Ustce; czerwone kółko to wybrana turbina")

        # (DEBUG) removed fallback `st.map` to avoid duplicate maps in UI

        # Wybór turbiny już wykonany wyżej; odwołaj się do `selected_fault`
        info = df_map[df_map["fault_id"] == selected_fault].iloc[0]

        st.subheader("🧭 Trasa port → turbina")
        ref_vessel_speed = vessels[0].speed_kn if (vessels and len(vessels) > 0) else 20.0
        distance_km = haversine(port_lat, port_lon, info["lat"], info["lon"])
        transit_h = transit_time_km(distance_km, ref_vessel_speed)

        duration_h = math.ceil(transit_h) * 2 + 8

        def find_feasible_window(windows, hs_thr, wind_thr, reported_h, duration_h):
            for w in sorted(windows, key=lambda w: w.start):
                if (w.hs_m <= hs_thr) and (w.wind_ms <= wind_thr):
                    start = max(w.start, reported_h)
                    if start + duration_h <= w.end:
                        return w
            return None

        w = find_feasible_window(
            windows, hs_thr, wind_thr, reported_h=0, duration_h=duration_h
        )

        color = [0, 200, 0] if w is not None else [220, 0, 0]
        status = (
            "Warunki OK – operacja możliwa w najbliższym oknie"
            if w is not None
            else "Warunki przekroczone – brak okna dla operacji"
        )

        st.write(f"**Odległość:** {pl_number(distance_km, 2)} km")
        st.write(f"**Czas tranzytu (1 strona):** {pl_number(transit_h, 2)} h")
        st.write(f"**Status pogodowy:** {status}")

        # --- ROUTE (static) ---
        route_data = pd.DataFrame(
            [
                {"lat": port_lat, "lon": port_lon},
                {"lat": info["lat"], "lon": info["lon"]},
            ]
        )
        route_layer = pdk.Layer(
            "LineLayer",
            data=route_data,
            get_source_position="[lon, lat]",
            get_target_position="[lon, lat]",
            get_color=color,
            get_width=line_width,
            pickable=True,
        )

        # --- VESSEL ANIMATION ---
        st.markdown("### 🚢 Animacja ruchu statku")
        # Use modular animation renderer (handles start/stop and session_state internally)
        visual.render_animation(
            float(info["lat"]),
            float(info["lon"]),
            port_lat,
            port_lon,
            hi_contrast,
            anim_speed,
            df_map=df_map,
            df_port=df_port,
            route_data=route_data,
            map_style=map_style_value,
            turbine_color=turbine_color,
            port_color=port_color,
            turbine_radius=turbine_radius,
            port_radius=port_radius,
            line_width=line_width,
        )

        st.markdown("---")

        # Gantt – harmonogram
        st.subheader("📅 Harmonogram napraw (Gantt)")
        df_gantt = df[df["start"].notna()].copy()
        if len(df_gantt) > 0:
            chart = (
                alt.Chart(df_gantt)
                .mark_bar()
                .encode(
                    x=alt.X("start:Q", title="Godzina startu"),
                    x2=alt.X2("end:Q", title="Godzina zakończenia"),
                    y=alt.Y("fault_id:N", title="Usterka", sort=None),
                    color=alt.Color("vessel_name:N", title="Statek"),
                    tooltip=[
                        tip("fault_id"),
                        tip("turbine_id"),
                        tip("vessel_name"),
                        tip("start"),
                        tip("end"),
                        tip("cost_pln", ",.0f"),
                        tip("priority"),
                        tip("distance_km", ",.2f"),
                        tip("transit_h", ",.2f"),
                    ],
                )
                .properties(height=450)
            )
            st.altair_chart(polish_numbers(chart), width="stretch")
        else:
            st.info("Brak zaplanowanych napraw dla zadanych parametrów.")

        st.markdown("---")

        # Tabela harmonogramu
        st.subheader("📋 Tabela harmonogramu")
        st.caption(
            "Koszt dnia pracy statku jest wpisany przy pierwszej naprawie tego dnia (kolejne mają 0). "
            "Jeden zespół pracuje najwyżej 12 h w każdych 24 h i ma 11 h nieprzerwanego odpoczynku; statek z dwoma zespołami może pracować całą dobę. "
            "Jeden zespół w tygodniu pracuje najwyżej 48 h i ma 35 h wolnego bez przerwy; statek z dwoma zespołami pracuje najwyżej 96 h w tygodniu (po 48 h na zespół)."
        )
        show_table(df.assign(power_mw=df["fault_id"].map({f.fault_id: f.power_mw for f in faults})))

        st.markdown("---")

        # --- Solver optymalny (PuLP) vs. heurystyka ---
        st.subheader("⚖️ Porównanie z rozwiązaniem optymalnym")
        solver_disabled = len(faults) > SOLVER_MAX_FAULTS
        if solver_disabled:
            st.caption(
                f"Porównanie z rozwiązaniem optymalnym dostępne dla ≤{SOLVER_MAX_FAULTS} usterek "
                f"(limit czasu obliczeń solvera). Zmniejsz „Liczbę usterek” i uruchom symulację ponownie."
            )
        if st.button(
            "Porównaj z rozwiązaniem optymalnym (PuLP)",
            disabled=solver_disabled,
            key="solve_optimal_btn",
        ):
            with st.spinner("Solver liczy (near-)optymalny harmonogram..."):
                sched_opt, cost_opt, meta = solve_optimal_schedule(
                    faults,
                    windows,
                    vessels,
                    hs_thr=hs_thr,
                    wind_thr=wind_thr,
                    energy_price_pln_mwh=energy_price,
                    horizon_h=14 * 24,
                    wind=wind_series,
                )
            st.session_state.optimal_data = (sched_opt, cost_opt, meta, energy_price)
            logger.info(
                "Optimal solver run: status=%s runtime_s=%.2f num_candidates=%s",
                meta["status"], meta["runtime_s"], meta["num_candidates"],
            )

        if st.session_state.get("optimal_data") is not None:
            sched_opt, cost_opt, meta, solved_price = st.session_state.optimal_data
            if solved_price != energy_price:
                st.caption(
                    f"Solver liczył przy cenie {solved_price} PLN/MWh. Kliknij ponownie, "
                    "aby przeliczyć dla nowej ceny."
                )
            planned_opt = sum(1 for r in sched_opt if r["start"] is not None)
            unplanned_opt = len(sched_opt) - planned_opt

            def change(diff, unit=""):
                # bez zmiany Streamlit rysowałby strzałkę w górę przy „0”
                return pl_number(diff) + unit if round(diff) else None

            c1, c2, c3 = st.columns(3)
            c1.metric("Koszt (heurystyka)", pl_number(tot_cost) + " PLN")
            c2.metric(
                "Koszt (optymalny)",
                pl_number(cost_opt) + " PLN",
                delta=change(cost_opt - tot_cost, " PLN"),
                delta_color="inverse",
            )
            c3.metric(
                "Niezaplanowane (optymalny)",
                unplanned_opt,
                delta=change(unplanned_opt - unplanned),
                delta_color="inverse",
            )

            mwh_opt = total_lost_energy_mwh(faults, sched_opt, 14 * 24, wind_series)
            pln_opt = mwh_opt * energy_price
            e1, e2, e3 = st.columns(3)
            e1.metric(
                "Utracona energia (optymalny)", pl_number(mwh_opt) + " MWh",
                delta=change(mwh_opt - lost_mwh, " MWh"), delta_color="inverse",
            )
            e2.metric(
                "Strata energii (optymalny)", pl_number(pln_opt) + " PLN",
                delta=change(pln_opt - lost_pln, " PLN"), delta_color="inverse",
            )
            e3.metric(
                "Koszt + strata (optymalny)", pl_number(cost_opt + pln_opt) + " PLN",
                delta=change(cost_opt + pln_opt - tot_cost - lost_pln, " PLN"), delta_color="inverse",
            )
            st.caption(
                "Solver najpierw maksymalizuje liczbę pilnych napraw, a dopiero potem "
                "minimalizuje koszt serwisu razem ze stratą energii. Operacje może zaczynać "
                "co 2 godziny (lub tam, gdzie heurystyka), więc „optimum” dotyczy tej siatki."
            )

            status_labels = {
                "optimal": ("✅ optimum dowiedzione", "teal"),
                "time_limit": ("⏱️ najlepsze znalezione (limit czasu)", "amber"),
                "infeasible": ("⛔ brak rozwiązania", "coral"),
                "no_candidates": ("⛔ brak wykonalnych kombinacji", "coral"),
            }
            label, tone = status_labels.get(meta["status"], (meta["status"], "amber"))
            st.markdown(
                f"""
                <div style="margin-top: 0.4rem;">
                    <span class="om-badge om-badge-{tone}">{label}</span>
                    <span style="color: #64748B; font-size: 0.85rem; margin-left: 0.6rem;">
                        czas: {pl_number(meta['runtime_s'], 1)} s · kandydatów: {pl_number(meta['num_candidates'])}
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )
    else:
        st.info(
            "Ustaw parametry po lewej i kliknij Start symulacji, aby wygenerować harmonogram."
        )

with tab2:
    st.markdown(
        "Symulacja dzień po dniu: nowe usterki napływają w czasie, a plan jest "
        "przeliczany na bieżąco na podstawie nierozwiązanego backlogu. Pokazuje, "
        "czy flota „nadąża” z naprawami, czy backlog rośnie bez końca."
    )

    rc1, rc2, rc3 = st.columns(3)
    with rc1:
        roll_horizon_days = st.slider(
            "Liczba dni symulacji", 7, 30, 14, key="roll_horizon_days"
        )
    with rc2:
        roll_total_faults = st.slider(
            "Liczba usterek (cały horyzont)", 20, 300, 100, key="roll_total_faults"
        )
    with rc3:
        roll_fleet_size = st.slider(
            "Liczba statków w flocie", 1, 6, 3, key="roll_fleet_size"
        )

    roll_run = st.button("Uruchom symulację wielodniową", key="roll_run_btn")

    st.markdown("---")

    if roll_run:
        f2 = gen_faults(n=roll_total_faults, seed=42, arrival_horizon_h=roll_horizon_days * 24)
        w2 = make_windows(roll_horizon_days)
        v2 = gen_vessels(count=roll_fleet_size)

        roll_progress = st.progress(0.0, text=f"🌊 Dzień 0/{roll_horizon_days}...")

        def _on_day_complete(day: int, total: int) -> None:
            roll_progress.progress(
                (day + 1) / total, text=f"🌊 Dzień {day + 1}/{total}..."
            )

        snapshots, df_committed = run_rolling_simulation(
            f2, w2, v2, roll_horizon_days,
            hs_thr=hs_thr, wind_thr=wind_thr,
            on_day_complete=_on_day_complete,
        )
        roll_progress.empty()
        st.session_state.rolling_data = (snapshots, df_committed)
        st.session_state.rolling_mwh = total_lost_energy_mwh(
            f2, df_committed.to_dict("records"), roll_horizon_days * 24,
            make_wind(roll_horizon_days),
        )
        logger.info(
            "Rolling simulation run: horizon_days=%s total_faults=%s fleet_size=%s",
            roll_horizon_days, roll_total_faults, roll_fleet_size,
        )

    if st.session_state.get("rolling_data") is not None:
        snapshots, df_committed = st.session_state.rolling_data
        df_snap = snapshots_to_dataframe(snapshots)

        st.subheader("📊 KPI – Symulacja wielodniowa")
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Rozwiązane naprawy", int(df_snap["resolved_today"].sum()))
        k2.metric("Backlog na koniec horyzontu", int(df_snap["backlog_after"].iloc[-1]))
        k3.metric("Łączny koszt [PLN]", pl_number(df_snap['cumulative_cost'].iloc[-1]))
        if st.session_state.get("rolling_mwh") is not None:
            k4.metric("Utracona energia [MWh]", pl_number(st.session_state.rolling_mwh))
            st.metric(
                "Wartość utraconej energii [PLN]",
                pl_number(st.session_state.rolling_mwh * energy_price),
            )

        st.markdown("---")

        st.subheader("📈 Backlog w czasie")
        st.altair_chart(
            polish_numbers(alt.Chart(df_snap)
            .mark_line(point=True)
            .encode(
                x=alt.X("day:Q", title="Dzień symulacji", axis=alt.Axis(tickMinStep=1, format="d")),
                y=alt.Y("backlog_after:Q", title="Usterki w backlogu"),
                tooltip=[tip("day"), tip("backlog_after"), tip("new_faults"), tip("resolved_today")],
            )
            .properties(height=300)),
            width="stretch",
        )

        st.subheader("📊 Nowe vs. rozwiązane usterki per dzień")
        long_df = df_snap.melt(
            id_vars="day",
            value_vars=["new_faults", "resolved_today"],
            var_name="seria",
            value_name="liczba",
        )
        long_df["seria"] = long_df["seria"].map(COLUMN_LABELS)
        st.altair_chart(
            polish_numbers(alt.Chart(long_df)
            .mark_bar()
            .encode(
                x=alt.X("day:O", title="Dzień symulacji"),
                y=alt.Y("liczba:Q", title="Liczba usterek"),
                color=alt.Color("seria:N", title="Seria"),
                xOffset="seria:N",
                tooltip=[tip("day"), alt.Tooltip("seria", title="Seria"), alt.Tooltip("liczba", title="Liczba")],
            )
            .properties(height=300)),
            width="stretch",
        )

        st.subheader("💰 Koszt skumulowany")
        st.altair_chart(
            polish_numbers(alt.Chart(df_snap)
            .mark_line(point=True)
            .encode(
                x=alt.X("day:Q", title="Dzień symulacji", axis=alt.Axis(tickMinStep=1, format="d")),
                y=alt.Y("cumulative_cost:Q", title="Koszt skumulowany [PLN]"),
                tooltip=[tip("day"), tip("cumulative_cost", ",.0f"), tip("cost_today", ",.0f")],
            )
            .properties(height=300)),
            width="stretch",
        )

        st.subheader("📅 Harmonogram zrealizowanych napraw (Gantt)")
        chart = gantt_chart(df_committed)
        if chart is not None:
            st.altair_chart(polish_numbers(chart), width="stretch")
        else:
            st.info("Brak zrealizowanych napraw dla zadanych parametrów.")

        st.subheader("🗒️ Dziennik symulacji")
        show_table(df_snap)
    else:
        st.info(
            "Ustaw parametry powyżej i kliknij „Uruchom symulację wielodniową”, "
            "aby zobaczyć jak backlog usterek zmienia się w czasie."
        )

with tab3:
    # Streamlit zawsze ustawia lang="en", przez co czytnik czyta polski tekst angielskim głosem
    st.html("<script>document.documentElement.lang = 'pl';</script>", unsafe_allow_javascript=True)
    st.subheader("🎓 Mentor – ucz się na własnej symulacji")
    if st.session_state.sim_data is None:
        st.info("Najpierw uruchom „Start symulacji”. Mentor wyjaśni jej wynik i pozwoli sprawdzić, co by się zmieniło przy innych ustawieniach. Zadania i quiz niżej działają od razu.")
    else:
        m_faults, m_windows, m_vessels, m_df, m_cost = st.session_state.sim_data
        p = st.session_state.sim_params
        st.caption(
            f"Analiza dotyczy ostatniej symulacji: Hs ≤ {pl_g(p['hs_thr'])} m, wiatr ≤ {pl_g(p['wind_thr'])} m/s, "
            f"pogoda: {p['weather']}, liczba statków: {len(m_vessels)}."
        )

        st.markdown("### 1. Dlaczego niektóre naprawy się nie udały?")
        faults_by_id = {f.fault_id: f for f in m_faults}
        unplanned_ids = m_df.loc[m_df["start"].isna(), "fault_id"].tolist()
        counts = {}
        if not unplanned_ids:
            st.success("Wszystkie usterki zostały zaplanowane. Spróbuj trudniejszych warunków: mniej statków, niższe progi albo zimowy miesiąc.")
        else:
            diagnoses = {
                fid: diagnose_unplanned(faults_by_id[fid], m_windows, m_vessels, p["hs_thr"], p["wind_thr"])
                for fid in unplanned_ids
            }
            counts = summarize_reasons(list(diagnoses.values()))
            names = {
                "NO_WINDOW": "brak okna pogodowego", "AFTER_WINDOWS": "zgłoszona po ostatnim oknie",
                "TOO_SHORT": "okna za krótkie", "BUSY": "statki zajęte", "NO_VESSEL": "brak statków", "CREW_LIMIT": "za długa dla załogi",
            }
            st.write(f"Niezaplanowane: **{len(unplanned_ids)}** z {len(m_faults)}. Główne przyczyny:")
            for code, n in sorted(counts.items(), key=lambda kv: -kv[1]):
                st.write(f"- {names.get(code, code)}: **{n}**")
            top = max(counts, key=counts.get)
            sample = next(t for fid, (c, t) in diagnoses.items() if c == top)
            st.info(f"**Wskazówka mentora.** {sample}")
            with st.expander("Wyjaśnienie dla każdej usterki"):
                st.dataframe(
                    pd.DataFrame(
                        [{"Usterka": fid, "Przyczyna": names.get(c, c), "Wyjaśnienie": t}
                         for fid, (c, t) in diagnoses.items()]
                    ),
                    hide_index=True, width="stretch",
                )

        st.markdown("### 2. Najpierw zgadnij, potem sprawdź")
        exp_key = st.selectbox("Wybierz zmianę", list(EXPERIMENTS), format_func=EXPERIMENTS.get, key="mentor_exp")
        guess = st.radio(
            "Jak zmieni się liczba zaplanowanych napraw?",
            ["Wzrośnie", "Nie zmieni się", "Spadnie"], horizontal=True, key="mentor_guess",
        )
        if st.button("Sprawdź moją odpowiedź", key="mentor_check"):
            st.session_state.mentor_result = (
                exp_key, guess,
                run_experiment(
                    exp_key, m_faults,
                    lambda hs, wd: make_windows(14, choice=p["weather"], hs=hs, wind=wd),
                    m_vessels, p["hs_thr"], p["wind_thr"], 14 * 24,
                    wind=p["wind_series"], energy_price=energy_price,
                ),
            )
        res = st.session_state.get("mentor_result")
        if res is not None:
            r_key, r_guess, r = res
            b, a = r["before"], r["after"]
            delta = a["planned"] - b["planned"]
            truth = "Wzrośnie" if delta > 0 else "Spadnie" if delta < 0 else "Nie zmieni się"
            (st.success if r_guess == truth else st.warning)(
                f"{'Dobrze!' if r_guess == truth else 'Nie tym razem.'} Twoja odpowiedź: {r_guess}. "
                f"Wynik: {truth.lower()} ({b['planned']} → {a['planned']} napraw)."
            )
            c1, c2, c3 = st.columns(3)
            d_cost, d_mwh = a["cost"] - b["cost"], a["lost_mwh"] - b["lost_mwh"]
            c1.metric("Zaplanowane naprawy", a["planned"], delta or None)
            c2.metric("Koszt [PLN]", pl_number(a["cost"]), pl_number(d_cost) if round(d_cost) else None, delta_color="inverse")
            c3.metric("Utracona energia [MWh]", pl_number(a["lost_mwh"]), pl_number(d_mwh) if round(d_mwh) else None, delta_color="inverse")
            d_pln = d_mwh * energy_price  # bieżąca cena z suwaka
            st.write(
                f"Koszt serwisu {pl_number(d_cost, signed=True)} PLN, wartość utraconej energii {pl_number(d_pln, signed=True)} PLN, "
                f"razem **{pl_number(d_cost + d_pln, signed=True)} PLN** (minus oznacza zysk)."
            )
            if r_key == "extra_vessel":
                st.caption("Dodatkowy statek zwiększa koszt dzienny floty, ale skraca przestoje turbin. Porównaj, czy zysk z energii pokrywa wydatek.")
            elif r_key == "strict_hs":
                st.caption("Ostrzejszy próg to większe bezpieczeństwo załóg, ale mniej godzin na pracę. Zwykle płaci się za to większymi stratami energii.")
            else:
                st.caption("Łagodniejszy próg daje więcej okien pracy, ale zwiększa ryzyko dla załóg. W prawdziwej eksploatacji progi wynikają z przepisów BHP, więc nie można ich obniżać dla wyniku.")

        st.markdown("### 3. Zapytaj mentora AI (opcjonalnie)")
        if not ai_available():
            st.caption("Mentor AI nie jest tu dostępny. Działa w wersji zainstalowanej na komputerze, z darmową Ollamą i modelem językowym (po polsku najlepiej Bielik), więc żadne dane nie wychodzą z komputera. Reszta aplikacji działa bez niego.")
        else:
            st.caption("Po kliknięciu do wybranego modelu (lokalna Ollama nie wysyła nic poza komputer; Hugging Face i Anthropic to zewnętrzne API) trafiają tylko liczby z tej symulacji i Twoje pytanie. Nie wpisuj w pytaniu danych osobowych. Mentor odpowiada pytaniem naprowadzającym, nie gotowym rozwiązaniem.")
            credit = model_credit()
            if credit:
                st.caption(credit)
            ai_question = st.text_input("Twoje pytanie", max_chars=500, key="ai_question",
                                        placeholder="np. Dlaczego tyle napraw się nie udało?")
            if st.button("Zapytaj mentora AI", key="ai_ask"):
                _planned = int(m_df["start"].notna().sum())
                _lost_mwh = total_lost_energy_mwh(
                    m_faults, m_df.to_dict("records"), 14 * 24, p["wind_series"]
                )
                _unplanned_ids = set(m_df.loc[m_df["start"].isna(), "fault_id"])
                _lost_unplanned = total_lost_energy_mwh(
                    [f for f in m_faults if f.fault_id in _unplanned_ids],
                    m_df.to_dict("records"), 14 * 24, p["wind_series"]
                )
                with st.spinner("Mentor AI myśli... (lokalny model na procesorze może potrwać do 1–2 minut)"):
                    st.session_state.ai_answer = ask_ai_mentor(
                        SimulationSummary(
                            n_faults=len(m_faults), planned=_planned, unplanned=len(m_faults) - _planned,
                            cost_pln=m_cost, lost_mwh=_lost_mwh, lost_pln=_lost_mwh * energy_price,
                            lost_unplanned_mwh=_lost_unplanned,
                            hs_thr=p["hs_thr"], wind_thr=p["wind_thr"], n_vessels=len(m_vessels),
                            weather=p["weather"], reasons=counts,
                        ),
                        ai_question,
                    )
            if st.session_state.get("ai_answer"):
                st.info(st.session_state.ai_answer)

    st.markdown("### 4. Zadania z celem: wybierz flotę")
    st.caption(
        f"Stały scenariusz: {TASK_FAULTS} usterek, {TASK_DAYS} dni, Hs ≤ {pl_g(TASK_HS_M)} m, wiatr ≤ {pl_g(TASK_WIND_MS)} m/s, "
        "plan układa heurystyka. Suwaki z góry strony nie mają tu znaczenia."
    )
    task = st.selectbox("Zadanie", TASKS, format_func=lambda t: t.title, key="task_pick")
    st.write(task.story)
    st.write(
        f"**Cel:** co najmniej {task.min_planned} napraw i koszt statków najwyżej "
        f"{pl_number(task.max_rent_pln)} PLN."
    )
    fleet_cols = st.columns(3)
    counts = []
    for i, (col, v) in enumerate(zip(fleet_cols, gen_vessels())):
        counts.append(
            col.radio(
                f"{v.name}: {v.teams} zesp., {pl_g(v.speed_kn)} węzłów, {pl_g(v.day_cost_pln / 1000)} tys. PLN/dzień",
                range(FLEET_MAX_PER_TYPE + 1), index=1, horizontal=True, key=f"task_fleet_{i}",
            )
        )
    if st.button("Sprawdź flotę", key="task_check"):
        st.session_state.task_result = (task.key, tuple(counts), evaluate_task(task, counts))
    shown = st.session_state.get("task_result")
    # wynik znika po zmianie zadania lub floty, żeby nie opisywał czegoś innego
    if shown is not None and shown[:2] == (task.key, tuple(counts)):
        result = shown[2]
        if result["passed"]:
            st.success("Zadanie zaliczone. Poszukaj, czy inna flota też spełnia cel, i porównaj „Koszt + strata”.")
        else:
            st.warning(f"Jeszcze nie. Podpowiedź: {task.hint}")
        for text, ok in result["goals"]:
            st.write(f"{'✅ Spełnione' if ok else '❌ Niespełnione'}: {text}")
        r1, r2, r3 = st.columns(3)
        r1.metric("Zaplanowane naprawy", f"{result['planned']} z {TASK_FAULTS}")
        r2.metric("Koszt statków [PLN]", pl_number(result["rent"]))
        r3.metric("Koszt + strata [PLN]", pl_number(result["total"]))

    st.markdown("### 5. Quiz: heurystyka i solver")
    answers = [
        st.radio(f"Pytanie {i + 1}: {q.text}", q.options, index=None, key=f"quiz_{i}")
        for i, q in enumerate(QUIZ)
    ]
    if st.button("Sprawdź quiz", key="quiz_check"):
        st.session_state.quiz_checked = True
    if st.session_state.get("quiz_checked"):
        score = 0
        for i, (q, answer) in enumerate(zip(QUIZ, answers)):
            if answer == q.options[q.correct]:
                score += 1
                st.success(f"Pytanie {i + 1}: dobrze. {q.explanation}")
            elif answer is None:
                st.info(f"Pytanie {i + 1}: brak odpowiedzi.")
            else:
                st.warning(f"Pytanie {i + 1}: nie tym razem. {q.explanation}")
        st.markdown(f"**Wynik quizu: {score} z {len(QUIZ)}.**")

    with st.expander("📖 Słowniczek"):
        st.markdown(
            "- **Hs** – znacząca wysokość fali; powyżej progu statek nie może bezpiecznie przekazać załogi na turbinę.\n"
            "- **Okno pogodowe** – ciągły okres, w którym Hs i wiatr mieszczą się pod progami.\n"
            "- **CTV** – statek serwisowy do przewozu techników do turbin.\n"
            "- **Zespół** – ekipa techników; jeden pracuje najwyżej 12 h na dobę i ma 11 h nieprzerwanego odpoczynku, w tygodniu pracuje najwyżej 48 h i ma 35 h wolnego bez przerwy; dwa mogą się zmieniać całą dobę (razem do 96 h w tygodniu).\n"
            "- **Backlog** – usterki zgłoszone, ale jeszcze nienaprawione.\n"
            "- **MWh utracone** – energia, której turbina nie wyprodukowała w czasie przestoju (moc turbiny × krzywa mocy przy danym wietrze, godzina po godzinie).\n"
            "- **Krzywa mocy** – turbina rusza przy ok. 3 m/s wiatru na piaście, pełną moc daje od 11,5 m/s, a powyżej 25 m/s się wyłącza.\n"
            "- **Heurystyka zachłanna** – plan budowany krok po kroku (najpierw ważne usterki), bez gwarancji optimum; solver MIP pokazuje, ile traci."
        )
