import os
import matplotlib.pyplot as plt
import pandas as pd

YEAR = 2013
CSV_FILE = "comptagevelo2013.csv"
CHART_FILE = "bike_path_2013_dynamics.png"

# Вибрані велодоріжки для аналізу (назви стовпців у датасеті Монреаля)
TOP_PATHS = ["Berri1", "Maisonneuve_1", "Rachel / Hôtel-de-Ville"]
SELECTED_PATH = "Berri1"


def load_bike_data(filename):
    """Завантажує CSV Монреаля з датою як індексом та фільтрує за YEAR."""
    if not os.path.exists(filename):
        raise FileNotFoundError(
            f"Не знайдено файл '{filename}'. Завантажте його з "
            "https://donnees.montreal.ca/fr/dataset/cyclistes"
        )

    df = None
    last_err = None
    attempts = [
        (",", "utf-8"),
        (",", "utf-8-sig"),
        (";", "latin1"),
        (";", "utf-8"),
    ]

    for sep, enc in attempts:
        try:
            candidate = pd.read_csv(filename, sep=sep, encoding=enc)
            candidate.columns = [col.strip() for col in candidate.columns]
            date_col = next(
                (
                    col
                    for col in candidate.columns
                    if col.lower() in {"date", "date_heure"}
                ),
                None,
            )
            if date_col is None or len(candidate.columns) <= 1:
                continue

            candidate[date_col] = pd.to_datetime(
                candidate[date_col], dayfirst=True, errors="coerce"
            )
            candidate = candidate.dropna(subset=[date_col]).set_index(date_col)
            candidate.index.name = "Date"
            df = candidate
            break
        except (ValueError, KeyError, UnicodeDecodeError) as err:
            last_err = err

    if df is None:
        raise ValueError(
            f"Не вдалося прочитати стовпець дати у '{filename}'. "
            f"Остання помилка: {last_err}"
        )

    df = df.sort_index()
    return df[df.index.year == YEAR].copy()


def analyze_bike_data(df):
    """Первинний аналіз, агрегації за 2013 рік та динаміка за місяцями."""
    print(df.head())
    print("\nInfo:")
    df.info()
    print("\nDescribe:\n", df.describe())

    bike_cols = df.select_dtypes(include="number").columns.tolist()
    if not bike_cols:
        raise ValueError("У датафреймі немає числових стовпців велодоріжок")

    # 1. Загальна кількість велосипедистів за 2013 рік для всіх велодоріжок
    total_all_paths = int(df[bike_cols].sum().sum())
    print(f"\nЗагальна кількість велосипедистів ({YEAR}): {total_all_paths}")

    # 2. Найбільш популярний місяць для трьох обраних велодоріжок
    paths = [col for col in TOP_PATHS if col in bike_cols] or bike_cols[:3]
    monthly_paths = df[paths].groupby(df.index.month).sum()
    print("\nПопулярні місяці для обраних велодоріжок:")
    for path in paths:
        best_month = int(monthly_paths[path].idxmax())
        best_count = int(monthly_paths[path].max())
        print(f"  {path}: місяць {best_month} ({best_count})")

    # 3. Групування за місяцями та динаміка однієї велодоріжки
    target_path = SELECTED_PATH if SELECTED_PATH in bike_cols else paths[0]
    monthly_series = df[target_path].groupby(df.index.month).sum()
    print(
        f"\nДинаміка '{target_path}' за місяцями ({YEAR}):\n",
        monthly_series,
    )

    return target_path, monthly_series


def plot_monthly_dynamics(monthly_series, path_name, out_file):
    """Будує та зберігає графік зміни кількості велосипедистів за місяцями."""
    plt.style.use("ggplot")
    fig, ax = plt.subplots(figsize=(15, 5))

    months = monthly_series.index.tolist()
    values = monthly_series.values

    ax.plot(months, values, marker="o", label=path_name)
    ax.set_title(f"Динаміка використання велодоріжки '{path_name}' ({YEAR})")
    ax.set_xlabel("Місяць")
    ax.set_ylabel("Кількість велосипедистів")
    ax.set_xticks(range(1, 13))
    ax.grid(True)
    ax.legend()

    fig.savefig(out_file, dpi=150, bbox_inches="tight")
    plt.show()
    print("Графік збережено у файл:", out_file)


def main():
    try:
        df = load_bike_data(CSV_FILE)
        target_path, monthly_series = analyze_bike_data(df)
        plot_monthly_dynamics(monthly_series, target_path, CHART_FILE)
    except (FileNotFoundError, ValueError, KeyError, OSError) as err:
        print("Помилка:", err)


if __name__ == "__main__":
    main()
