import csv
import os
import pandas as pd
import requests

# Параметри з ПР №5 (Варіант 7)
indicator = "NE.EXP.GNFS.ZS"
year = "2019"
country = "all"
countries_url = "https://api.worldbank.org/v2/country"

# Файли проєкту
csv_file = "exports_2019.csv"
enriched_csv_file = "exports_2019_enriched.csv"
analysis_csv_file = "exports_2019_analysis.csv"

MAIN_COL = "Exports of goods and services (% of GDP)"
EXTRA_INDICATORS = {
    "NY.GDP.PCAP.CD": "GDP_per_capita_USD",
    "SP.POP.TOTL": "Population_total",
}


# Код з ПР №5: отримання кодів реальних країн (без агрегатів)
def get_country_codes(api_url):
    country_ids = set()
    page = 1

    while True:
        r = requests.get(
            api_url,
            params={"format": "json", "per_page": 500, "page": page},
            timeout=30,
        )
        r.raise_for_status()
        payload = r.json()
        if not isinstance(payload, list) or len(payload) < 2 or not payload[1]:
            break

        for entry in payload[1]:
            region = entry.get("region") or {}
            entry_id = (entry.get("id") or "").strip().upper()
            if region.get("id") != "NA" and entry_id:
                country_ids.add(entry_id)

        if page >= int((payload[0] or {}).get("pages") or 1):
            break
        page += 1

    return country_ids


def fetch_indicator_map(code, target_year, country_codes):
    url = f"https://api.worldbank.org/v2/country/all/indicator/{code}"
    values = {}
    page = 1

    while True:
        r = requests.get(
            url,
            params={"date": target_year, "format": "json", "per_page": 500, "page": page},
            timeout=30,
        )
        r.raise_for_status()
        payload = r.json()
        if not isinstance(payload, list) or len(payload) < 2 or not payload[1]:
            break

        for item in payload[1]:
            info = item.get("country") or {}
            cid = (info.get("id") or "").strip().upper()
            iso3 = (item.get("countryiso3code") or "").strip().upper()
            name = (info.get("value") or "").strip()
            val = item.get("value")
            if (cid in country_codes or iso3 in country_codes) and name and val is not None:
                values[name.lower()] = float(val)

        if page >= int((payload[0] or {}).get("pages") or 1):
            break
        page += 1

    return values


def enrich_csv(base_csv, out_csv, target_year, country_codes):
    maps = {
        col: fetch_indicator_map(code, target_year, country_codes)
        for code, col in EXTRA_INDICATORS.items()
    }
    extra_cols = list(EXTRA_INDICATORS.values())

    with open(base_csv, "r", newline="", encoding="utf-8") as f:
        rows = []
        for row in csv.DictReader(f):
            name = (row.get("Country") or "").strip()
            key = name.lower()
            rec = {
                "Country": name,
                "Year": row.get("Year", target_year),
                MAIN_COL: row.get(MAIN_COL, ""),
            }
            for col in extra_cols:
                rec[col] = maps[col].get(key, "")
            rows.append(rec)

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["Country", "Year", MAIN_COL] + extra_cols)
        writer.writeheader()
        writer.writerows(rows)


def analyze_data(source_csv, out_csv):
    df = pd.read_csv(source_csv, encoding="utf-8")
    extra_cols = list(EXTRA_INDICATORS.values())

    # Базовий аналіз
    print("\nПочаткові дані:\n", df)
    print("\nПерші 3 рядки:\n", df.head(3))
    print("\nInfo:")
    df.info()
    print("\nТипи даних:\n", df.dtypes)
    print("\nРозмір:", df.shape)
    print("\nОписова статистика:\n", df.describe())

    # Попереднє оброблення
    df["Year"] = pd.to_numeric(df["Year"], errors="coerce")
    for col in [MAIN_COL] + extra_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["Country", "Year", MAIN_COL] + extra_cols).copy()
    df["Year"] = df["Year"].astype(int)

    df["Exports_per_capita_USD"] = (df[MAIN_COL] / 100.0) * df["GDP_per_capita_USD"]
    df["Export_level"] = pd.cut(
        df[MAIN_COL],
        bins=[-float("inf"), 25.0, 60.0, float("inf")],
        labels=["Low (<25%)", "Medium (25-60%)", "High (>60%)"],
    )

    filtered_df = df[df[MAIN_COL] > 50.0].copy()
    sorted_df = df.sort_values(by=MAIN_COL, ascending=False).copy()
    print("\nФільтрація (>50%):\n", filtered_df.head(10))
    print("\nСортування (топ-10):\n", sorted_df.head(10))

    # Групування та агрегація
    grouped_df = (
        df.groupby("Export_level", observed=False)[MAIN_COL]
        .agg(count="count", mean="mean", min="min", max="max")
        .reset_index()
    )
    unique_countries = df["Country"].nunique()
    grouped_df["unique_countries_total"] = unique_countries

    print("\nГрупування:\n", grouped_df)
    print("Унікальних країн:", unique_countries)

    grouped_df.to_csv(out_csv, index=False, encoding="utf-8-sig")
    print("Збережено у файл:", out_csv)


def main():
    if not os.path.exists(csv_file):
        print(f"Помилка: не знайдено файл '{csv_file}'. Покладіть його у папку проєкту.")
        return

    try:
        country_codes = get_country_codes(countries_url)
        enrich_csv(csv_file, enriched_csv_file, year, country_codes)
        analyze_data(enriched_csv_file, analysis_csv_file)
    except (requests.exceptions.RequestException, OSError, ValueError, KeyError) as err:
        print("Помилка виконання:", err)


if __name__ == "__main__":
    main()