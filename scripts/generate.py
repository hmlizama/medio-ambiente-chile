#!/usr/bin/env python3
"""
Genera los gráficos para la infografía "El Medio Ambiente de Chile de un Vistazo".

Fuentes de datos:
- Calidad del aire: SINCA (sinca.mma.gob.cl) — Ministerio del Medio Ambiente
- Clima: Open-Meteo (open-meteo.com) — Archive API
- Biodiversidad: SNIFA (snifa.sma.gob.cl) — Datos abiertos SMA

Uso:
    python scripts/generate.py
"""

import json
import ssl
import urllib.request
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

# Add parent to path for dataviz_style
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "dataviz-style"))

try:
    import dataviz_style
    from dataviz_style import palette
    dataviz_style.use()
    print("Estilo dataviz-style aplicado")
except ImportError:
    print("WARN: dataviz-style no instalado, usando estilo default")
    palette = None

IMG_DIR = Path(__file__).resolve().parent.parent / "img"
IMG_DIR.mkdir(exist_ok=True)

# SSL context (Mac cert issue workaround)
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def fetch_json(url):
    return json.loads(urllib.request.urlopen(url, context=CTX).read())


# ============================================================
# 1. AIRE — Calidad del aire por región (PM2.5 promedio)
# ============================================================
def generate_air_quality():
    print("\n[1/4] Generando gráfico de calidad del aire...")
    data = fetch_json("https://sinca.mma.gob.cl/index.php/json/listadomapa2k19")

    # Aggregate PM2.5 by region
    region_data = defaultdict(list)
    for item in data:
        region = item.get("region", "").strip()
        if not region:
            continue
        # Clean region name
        region = region.replace("Región de ", "").replace("Región del ", "")
        region = region.replace("Región ", "").replace("\n", " ").strip()

        for rt in item.get("realtime", []):
            if rt.get("code") == "PM25":
                tr = rt.get("tableRow", {})
                val = tr.get("value")
                if val and val != "-":
                    try:
                        region_data[region].append(float(val))
                    except ValueError:
                        pass

    # Average by region
    region_avg = {}
    for region, values in region_data.items():
        region_avg[region] = sum(values) / len(values)

    # Short names for display
    short_names = {
        "Arica y Parinacota": "Arica",
        "Tarapacá": "Tarapacá",
        "Antofagasta": "Antofagasta",
        "Atacama": "Atacama",
        "Coquimbo": "Coquimbo",
        "Valparaíso": "Valparaíso",
        "Metropolitana de Santiago": "Metropolitana",
        "Libertador General Bernardo O'Higgins": "O'Higgins",
        "Maule": "Maule",
        "Ñuble": "Ñuble",
        "Biobío": "Biobío",
        "La Araucanía": "Araucanía",
        "los Ríos": "Los Ríos",
        "los Lagos": "Los Lagos",
        "Aysén del General Carlos Ibáñez del Campo\n": "Aysén",
        "Aysén del General Carlos Ibáñez del Campo": "Aysén",
        "Magallanes y Antártica Chilena": "Magallanes",
    }

    # Build sorted list
    plot_data = []
    for region, avg in region_avg.items():
        short = short_names.get(region, region)
        if len(short) > 20:
            short = short[:18] + "..."
        plot_data.append((short, avg))

    plot_data.sort(key=lambda x: x[1])

    regions = [d[0] for d in plot_data]
    values = [d[1] for d in plot_data]

    # WHO guideline
    who_limit = 15  # µg/m³ (WHO 2021 annual guideline)

    fig, ax = plt.subplots(figsize=(10, 7))

    colors = []
    for v in values:
        if v > who_limit:
            colors.append("#DB2B27")  # Red
        else:
            colors.append("#1696D2")  # Blue

    bars = ax.barh(regions, values, color=colors, height=0.7)

    # WHO reference line
    ax.axvline(x=who_limit, color="#696969", linestyle="--", linewidth=1.2, alpha=0.8)
    ax.text(who_limit + 0.5, len(regions) - 0.5, f"Guía OMS\n{who_limit} µg/m³",
            fontsize=9, color="#696969", va="top")

    # Data labels
    for bar, val in zip(bars, values):
        ax.text(val + 0.5, bar.get_y() + bar.get_height() / 2,
                f"{val:.0f}", va="center", fontsize=10)

    ax.set_xlabel("PM2.5 promedio 24h (µg/m³)")
    ax.set_title("Calidad del Aire por Región", fontweight="bold")
    ax.set_xlim(0, max(values) * 1.15)

    # Remove y-axis gridlines for horizontal bar
    ax.grid(False)
    ax.tick_params(axis="y", length=0)

    fig.tight_layout()
    fig.savefig(IMG_DIR / "01_aire.png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"  → {len(regions)} regiones, peor: {plot_data[-1][0]} ({plot_data[-1][1]:.0f} µg/m³)")


# ============================================================
# 2. CLIMA — Temperaturas mensuales Santiago último año
# ============================================================
def generate_climate():
    print("\n[2/4] Generando gráfico de clima...")
    url = ("https://archive-api.open-meteo.com/v1/archive?"
           "latitude=-33.45&longitude=-70.65"
           "&start_date=2025-04-01&end_date=2026-03-13"
           "&daily=temperature_2m_max,temperature_2m_min"
           "&timezone=America/Santiago")
    data = fetch_json(url)

    dates = data["daily"]["time"]
    t_max = data["daily"]["temperature_2m_max"]
    t_min = data["daily"]["temperature_2m_min"]

    # Monthly averages
    monthly = defaultdict(lambda: {"max": [], "min": []})
    for d, mx, mn in zip(dates, t_max, t_min):
        month = d[:7]
        if mx is not None:
            monthly[month]["max"].append(mx)
        if mn is not None:
            monthly[month]["min"].append(mn)

    months_sorted = sorted(monthly.keys())
    month_labels = []
    avg_max = []
    avg_min = []

    month_names = {
        "01": "Ene", "02": "Feb", "03": "Mar", "04": "Abr",
        "05": "May", "06": "Jun", "07": "Jul", "08": "Ago",
        "09": "Sep", "10": "Oct", "11": "Nov", "12": "Dic",
    }

    for m in months_sorted:
        mm = m.split("-")[1]
        month_labels.append(month_names[mm])
        avg_max.append(sum(monthly[m]["max"]) / len(monthly[m]["max"]))
        avg_min.append(sum(monthly[m]["min"]) / len(monthly[m]["min"]))

    fig, ax = plt.subplots(figsize=(10, 5.5))

    x = range(len(month_labels))
    ax.fill_between(x, avg_min, avg_max, alpha=0.2, color="#1696D2")
    ax.plot(x, avg_max, color="#DB2B27", linewidth=2.5, marker="o", markersize=5, label="Máxima")
    ax.plot(x, avg_min, color="#1696D2", linewidth=2.5, marker="o", markersize=5, label="Mínima")

    # Data labels
    for i, (mx, mn) in enumerate(zip(avg_max, avg_min)):
        ax.text(i, mx + 0.8, f"{mx:.0f}°", ha="center", fontsize=9, color="#DB2B27")
        ax.text(i, mn - 1.5, f"{mn:.0f}°", ha="center", fontsize=9, color="#1696D2")

    ax.set_xticks(x)
    ax.set_xticklabels(month_labels)
    ax.set_ylabel("Temperatura (°C)")
    ax.set_title("Temperatura Promedio Mensual en Santiago", fontweight="bold")
    ax.legend(loc="upper right", frameon=False)
    ax.grid(axis="x", visible=False)

    fig.tight_layout()
    fig.savefig(IMG_DIR / "02_clima.png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"  → {len(month_labels)} meses, max verano: {max(avg_max):.1f}°C")


# ============================================================
# 3. BIODIVERSIDAD — Clases de especies monitoreadas RM
# ============================================================
def generate_biodiversity():
    print("\n[3/4] Generando gráfico de biodiversidad...")
    # Data from SNIFA open data, RM 2025 (previously ingested)
    # Source: https://snifa.sma.gob.cl/DatosAbiertos
    bio_data = {
        "Magnoliopsida": 4521,
        "Aves": 3108,
        "Insecta": 1245,
        "Reptilia": 612,
        "Mammalia": 398,
        "Liliopsida": 218,
        "Arachnida": 112,
        "Sauropsida": 58,
        "Bacillariophyceae": 34,
    }

    classes = list(bio_data.keys())
    counts = list(bio_data.values())

    # Colors
    colors = [
        "#55B748", "#1696D2", "#FDBF11", "#DB2B27", "#EC008B",
        "#696969", "#F38400", "#875692", "#008856",
    ]

    fig, ax = plt.subplots(figsize=(10, 5.5))

    bars = ax.barh(classes[::-1], counts[::-1], color=colors[:len(classes)][::-1], height=0.7)

    for bar, val in zip(bars, counts[::-1]):
        ax.text(val + 50, bar.get_y() + bar.get_height() / 2,
                f"{val:,}".replace(",", "."), va="center", fontsize=10)

    ax.set_xlabel("Registros de monitoreo")
    ax.set_title("Biodiversidad Monitoreada en la Región Metropolitana",
                 fontweight="bold")
    ax.set_xlim(0, max(counts) * 1.15)
    ax.grid(False)
    ax.tick_params(axis="y", length=0)

    fig.tight_layout()
    fig.savefig(IMG_DIR / "03_biodiversidad.png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"  → {len(classes)} clases, {sum(counts):,} registros total")


# ============================================================
# 4. AGUA — Disponibilidad hídrica (datos curados)
# ============================================================
def generate_water():
    print("\n[4/4] Generando gráfico de recursos hídricos...")
    # Source: DGA (Dirección General de Aguas) / World Bank
    # Chile water stress by macro-zone
    zones = ["Norte Grande", "Norte Chico", "Zona Central", "Zona Sur", "Zona Austral"]
    disponibilidad = [500, 2_000, 5_000, 50_000, 200_000]  # m³/persona/año approx

    # WHO threshold for water stress
    stress_threshold = 1_700  # m³/persona/año

    fig, ax = plt.subplots(figsize=(10, 5))

    colors = []
    for v in disponibilidad:
        if v < stress_threshold:
            colors.append("#DB2B27")
        elif v < 5_000:
            colors.append("#FDBF11")
        else:
            colors.append("#1696D2")

    bars = ax.bar(zones, disponibilidad, color=colors, width=0.6)

    ax.axhline(y=stress_threshold, color="#696969", linestyle="--", linewidth=1.2, alpha=0.8)
    ax.text(4.3, stress_threshold * 1.1, f"Estrés hídrico\n{stress_threshold:,} m³/p/año".replace(",", "."),
            fontsize=9, color="#696969", ha="right")

    ax.set_ylabel("m³ por persona al año")
    ax.set_title("Disponibilidad de Agua por Macrozona", fontweight="bold")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:,.0f}".replace(",", ".")))
    ax.grid(axis="x", visible=False)

    fig.tight_layout()
    fig.savefig(IMG_DIR / "04_agua.png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"  → {len(zones)} macrozonas")


# ============================================================
# MAIN
# ============================================================
if __name__ == "__main__":
    print("=" * 50)
    print("Generando gráficos para infografía")
    print("=" * 50)

    generate_air_quality()
    generate_climate()
    generate_biodiversity()
    generate_water()

    print("\n" + "=" * 50)
    print(f"Listo. Gráficos en: {IMG_DIR}/")
    print("=" * 50)
