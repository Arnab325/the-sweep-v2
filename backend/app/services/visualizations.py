"""Adaptive SVG visualizations for The Sweep analysis results."""

from html import escape
from itertools import combinations

import numpy as np
import pandas as pd


MAX_CATEGORIES = 8
MAX_NUMERIC_COLUMNS = 8
MAX_SCATTER_CHARTS = 4


def build_charts(frame: pd.DataFrame, analysis: dict) -> list[dict]:
    """
    Build adaptive visualizations based on the structure of the dataset.

    Supported visualization decisions:

    - Column completeness       -> bar
    - Missing values            -> bar
    - Numeric distribution      -> histogram
    - Category + count          -> bar
    - Category share            -> donut
    - Many categories           -> horizontal bar
    - Category + numeric        -> bar
    - Date/time + numeric       -> line
    - Numeric + numeric         -> scatter
    - Numeric correlation       -> scatter
    """

    charts: list[dict] = []

    numeric_columns = _numeric_columns(frame, analysis)
<<<<<<< HEAD
    date_columns = _date_columns(frame, analysis)
=======
    date_columns = _date_columns(frame)
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
    categorical_columns = _categorical_columns(
        frame,
        numeric_columns,
        date_columns,
    )

    # ---------------------------------------------------------
    # 1. COLUMN COMPLETENESS
    # ---------------------------------------------------------

    quality = {
        str(name): max(
            0,
            100 - float(item["missing_percent"]),
        )
        for name, item in analysis.get("column_quality", {}).items()
    }

    if quality:
        top_quality = dict(
            sorted(
                quality.items(),
                key=lambda item: item[1],
            )[:20]
        )

        charts.append(
            {
                "id": "column-completeness",
                "title": "Completeness by column",
                "kind": "bar",
                "unit": "percent",
                "orientation": "horizontal",
                "svg": _bar_chart(
                    top_quality,
                    "Percent complete",
                    "#668a76",
                    horizontal=True,
                ),
            }
        )

    # ---------------------------------------------------------
    # 2. MISSING VALUES
    # ---------------------------------------------------------

    missing = dict(
        sorted(
            (
                (str(name), int(count))
                for name, count in analysis.get(
                    "missing_values",
                    {},
                ).items()
                if count
            ),
            key=lambda item: item[1],
            reverse=True,
        )[:20]
    )

    if missing:
        charts.append(
            {
                "id": "missing-values",
                "title": "Missing values by column",
                "kind": "bar",
                "orientation": "horizontal",
                "svg": _bar_chart(
                    missing,
                    "Missing cells",
                    "#d97757",
                    horizontal=True,
                ),
            }
        )

    # ---------------------------------------------------------
    # 3. NUMERIC DISTRIBUTIONS
    # ---------------------------------------------------------

    for index, name in enumerate(
        numeric_columns[:MAX_NUMERIC_COLUMNS]
    ):
        values = _numeric_values(frame[name])

        if not len(values):
            continue

        counts, edges = np.histogram(
            values,
            bins=min(
                12,
                max(
                    4,
                    int(np.sqrt(len(values))),
                ),
            ),
        )

        labels = [
            _short(
                f"{edges[i]:g}–{edges[i + 1]:g}",
                20,
            )
            for i in range(len(counts))
        ]

        chart_values = {
            label: int(count)
            for label, count in zip(labels, counts)
        }

        charts.append(
            {
                "id": f"numeric-distribution-{index + 1}",
                "title": f"Distribution: {name}",
                "kind": "histogram",
                "svg": _bar_chart(
                    chart_values,
                    "Rows in range",
                    "#4f7d72",
                    dense=True,
                ),
            }
        )

    # ---------------------------------------------------------
    # 4. CATEGORY COUNT + CATEGORY SHARE
    # ---------------------------------------------------------

    for index, name in enumerate(
        categorical_columns[:4]
    ):
        series = (
            frame[name]
            .dropna()
            .astype(str)
            .str.strip()
        )

        if series.empty:
            continue

        counts = series.value_counts()

        if counts.empty:
            continue

        # More than 8 categories -> horizontal bar.
        if len(counts) > MAX_CATEGORIES:
            top = counts.head(MAX_CATEGORIES)

            values = {
                _short(str(label), 24): int(value)
                for label, value in top.items()
            }

            charts.append(
                {
                    "id": f"category-counts-{index + 1}",
                    "title": f"Most common values: {name}",
                    "kind": "bar",
                    "orientation": "horizontal",
                    "svg": _bar_chart(
                        values,
                        "Rows",
                        "#7188a6",
                        horizontal=True,
                    ),
                }
            )

        else:
            top = counts.head(MAX_CATEGORIES)

            values = {
                _short(str(label), 24): int(value)
                for label, value in top.items()
            }

            # Count chart
            charts.append(
                {
                    "id": f"category-counts-{index + 1}",
                    "title": f"Most common values: {name}",
                    "kind": "bar",
                    "svg": _bar_chart(
                        values,
                        "Rows",
                        "#7188a6",
                    ),
                }
            )

            # Share / donut chart
            if len(top) >= 2:
                donut_values = {
                    _short(str(label), 22): int(value)
                    for label, value in top.items()
                }

                charts.append(
                    {
                        "id": f"category-share-{index + 1}",
                        "title": f"Share of values: {name}",
                        "kind": "donut",
                        "svg": _donut_chart(
                            donut_values,
                            f"Share: {name}",
                        ),
                    }
                )

    # ---------------------------------------------------------
    # 5. CATEGORY + NUMERIC
    # ---------------------------------------------------------

    category_numeric_count = 0

    for category in categorical_columns:
        if category_numeric_count >= 4:
            break

        for numeric in numeric_columns:
            grouped = _category_numeric_summary(
                frame,
                category,
                numeric,
            )

            if grouped is None or grouped.empty:
                continue

            # Avoid extremely high-cardinality categories.
            if len(grouped) > 12:
                grouped = grouped.head(8)

            values = {
                _short(str(label), 22): float(value)
                for label, value in grouped.items()
            }

            charts.append(
                {
                    "id": (
                        f"category-numeric-"
                        f"{category_numeric_count + 1}"
                    ),
                    "title": f"{numeric} by {category}",
                    "kind": "bar",
                    "relationship": "category_numeric",
                    "svg": _bar_chart(
                        values,
                        f"Average {numeric}",
                        "#6f8fb3",
                        horizontal=len(values) >= 6,
                        decimal=True,
                    ),
                }
            )

            category_numeric_count += 1
            break

    # ---------------------------------------------------------
    # 6. DATE/TIME + NUMERIC -> LINE
    # ---------------------------------------------------------

    line_count = 0

    for date_column in date_columns:
        if line_count >= 3:
            break

        parsed_dates = pd.to_datetime(
            frame[date_column],
            errors="coerce",
        )

        for numeric in numeric_columns:
            numeric_values = pd.to_numeric(
                frame[numeric],
                errors="coerce",
            )

            temp = pd.DataFrame(
                {
                    "date": parsed_dates,
                    "value": numeric_values,
                }
            ).dropna()

            if len(temp) < 3:
                continue

            # Aggregate duplicate dates.
            temp = (
                temp.groupby("date", as_index=False)["value"]
                .mean()
                .sort_values("date")
            )

            if len(temp) < 3:
                continue

            # Keep the chart readable.
            if len(temp) > 120:
                step = max(1, len(temp) // 120)
                temp = temp.iloc[::step]

            points = [
                (
                    row["date"].strftime("%Y-%m-%d"),
                    float(row["value"]),
                )
                for _, row in temp.iterrows()
            ]

            charts.append(
                {
                    "id": f"time-series-{line_count + 1}",
                    "title": f"{numeric} over time",
                    "kind": "line",
                    "relationship": "date_numeric",
                    "svg": _line_chart(
                        points,
                        date_column,
                        numeric,
                    ),
                }
            )

            line_count += 1
            break

    # ---------------------------------------------------------
    # 7. NUMERIC + NUMERIC -> SCATTER / CORRELATION
    # ---------------------------------------------------------

    scatter_count = 0

    for x_column, y_column in combinations(
        numeric_columns,
        2,
    ):
        if scatter_count >= MAX_SCATTER_CHARTS:
            break

        temp = pd.DataFrame(
            {
                "x": pd.to_numeric(
                    frame[x_column],
                    errors="coerce",
                ),
                "y": pd.to_numeric(
                    frame[y_column],
                    errors="coerce",
                ),
            }
        ).replace(
            [np.inf, -np.inf],
            np.nan,
        ).dropna()

        if len(temp) < 3:
            continue

        if temp["x"].nunique() < 2:
            continue

        if temp["y"].nunique() < 2:
            continue

        correlation = temp["x"].corr(temp["y"])

        if pd.isna(correlation):
            continue

        # Keep SVG readable for very large datasets.
        points = _sample_points(
            temp,
            max_points=300,
        )

        charts.append(
            {
                "id": f"correlation-{scatter_count + 1}",
                "title": f"{x_column} vs {y_column}",
                "kind": "scatter",
                "relationship": "correlation",
                "correlation": round(
                    float(correlation),
                    3,
                ),
                "svg": _scatter_chart(
                    points,
                    x_column,
                    y_column,
                    float(correlation),
                ),
            }
        )

        scatter_count += 1

    return charts


# =============================================================
# COLUMN DETECTION
# =============================================================


def _numeric_columns(
    frame: pd.DataFrame,
    analysis: dict,
) -> list[str]:
<<<<<<< HEAD
    known_numeric = [
        str(name)
        for name in analysis.get("numeric_statistics", {}).keys()
    ]
    result = [name for name in known_numeric if name in frame.columns]
    result_set = set(result)

    # Fallback detection: check a bounded sample before converting an entire column.
    for column in frame.columns:
        name = str(column)
        if name in result_set:
            continue
        series = frame[column]
        if pd.api.types.is_bool_dtype(series):
            continue
        sample = series.dropna().head(256)
        if sample.empty:
            continue
        if pd.to_numeric(sample, errors="coerce").notna().mean() < 0.85:
            continue
        converted = pd.to_numeric(series, errors="coerce")
        if converted.notna().mean() >= 0.85:
            result.append(name)
            result_set.add(name)
=======

    known_numeric = [
        str(name)
        for name in analysis.get(
            "numeric_statistics",
            {},
        ).keys()
    ]

    result = [
        name
        for name in known_numeric
        if name in frame.columns
    ]

    # Fallback detection.
    for column in frame.columns:
        name = str(column)

        if name in result:
            continue

        converted = pd.to_numeric(
            frame[column],
            errors="coerce",
        )

        if converted.notna().mean() >= 0.85:
            result.append(name)
>>>>>>> b4abb6a86acae37450323819053de10423ea1772

    return result


<<<<<<< HEAD
def _date_columns(frame: pd.DataFrame, analysis: dict | None = None) -> list[str]:
    import warnings

    result: list[str] = []
    seen: set[str] = set()

    # Reuse already-detected date columns from profile().
    if analysis is not None:
        for name in analysis.get("potential_date_columns", []):
            name_str = str(name)
            if name_str in frame.columns and name_str not in seen:
                result.append(name_str)
                seen.add(name_str)

    for column in frame.columns:
        name_str = str(column)
        if name_str in seen:
            continue
        series = frame[column]
        if pd.api.types.is_datetime64_any_dtype(series):
            result.append(name_str)
            seen.add(name_str)
            continue

        name = name_str.lower()
        if not any(token in name for token in ("date", "time", "timestamp", "year", "month")):
            continue

        sample = series.dropna().head(256)
        if sample.empty:
            continue
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            parsed = pd.to_datetime(pd.unique(sample), errors="coerce", format="mixed")
        valid_set = {val for val, ok in zip(pd.unique(sample), pd.notna(parsed)) if ok}
        if valid_set and float(sample.isin(valid_set).mean()) >= 0.70:
            result.append(name_str)
            seen.add(name_str)
=======
def _date_columns(frame: pd.DataFrame) -> list[str]:
    result: list[str] = []

    for column in frame.columns:
        series = frame[column]

        if pd.api.types.is_datetime64_any_dtype(series):
            result.append(str(column))
            continue

        name = str(column).lower()

        date_name_signal = any(
            token in name
            for token in (
                "date",
                "time",
                "timestamp",
                "year",
                "month",
            )
        )

        if not date_name_signal:
            continue

        parsed = pd.to_datetime(
            series,
            errors="coerce",
        )

        if parsed.notna().mean() >= 0.70:
            result.append(str(column))
>>>>>>> b4abb6a86acae37450323819053de10423ea1772

    return result


def _categorical_columns(
    frame: pd.DataFrame,
    numeric_columns: list[str],
    date_columns: list[str],
) -> list[str]:

    result = []

    for column in frame.columns:
        name = str(column)

        if name in numeric_columns:
            continue

        if name in date_columns:
            continue

        result.append(name)

    return result


# =============================================================
# DATA HELPERS
# =============================================================


def _numeric_values(series: pd.Series) -> np.ndarray:
    values = pd.to_numeric(
        series,
        errors="coerce",
    ).to_numpy(dtype=float)

    return values[np.isfinite(values)]


def _category_numeric_summary(
    frame: pd.DataFrame,
    category: str,
    numeric: str,
) -> pd.Series | None:

    temp = pd.DataFrame(
        {
            "category": frame[category].astype(str),
            "value": pd.to_numeric(
                frame[numeric],
                errors="coerce",
            ),
        }
    )

    temp = temp.replace(
        [np.inf, -np.inf],
        np.nan,
    ).dropna()

    if temp.empty:
        return None

    grouped = (
        temp.groupby("category")["value"]
        .mean()
        .sort_values(ascending=False)
    )

    return grouped


def _sample_points(
    frame: pd.DataFrame,
    max_points: int,
) -> list[tuple[float, float]]:

    if len(frame) <= max_points:
        selected = frame
    else:
        indexes = np.linspace(
            0,
            len(frame) - 1,
            max_points,
            dtype=int,
        )
        selected = frame.iloc[indexes]

    return [
        (
            float(row.x),
            float(row.y),
        )
        for row in selected.itertuples()
    ]


# =============================================================
# BAR CHART
# =============================================================


def _bar_chart(
    values: dict[str, float],
    axis_label: str,
    color: str,
    dense: bool = False,
    horizontal: bool = False,
    decimal: bool = False,
) -> str:

    if not values:
        return ""

    if horizontal:
        return _horizontal_bar_chart(
            values,
            axis_label,
            color,
            decimal=decimal,
        )

    width = 760
    left = 180
    right = 28

    row_height = 23 if dense else 31
    height = max(
        120,
        62 + row_height * max(1, len(values)),
    )

    max_value = max(
        values.values(),
        default=1,
    ) or 1

    plot_width = width - left - right

    rows = []

    for i, (label, value) in enumerate(values.items()):

        y = 38 + i * row_height

        bar_width = max(
            1,
            plot_width * float(value) / max_value,
        )

        display_value = (
            f"{float(value):.2f}"
            if decimal
            else str(int(value))
        )

        rows.append(
            f'<text x="{left - 10}" '
            f'y="{y + 13}" '
            f'text-anchor="end" '
            f'class="label">'
            f"{escape(label)}"
            f"</text>"
            f'<rect x="{left}" '
            f'y="{y}" '
            f'width="{bar_width:.1f}" '
            f'height="15" '
            f'rx="4" '
            f'fill="{color}"/>'
            f'<text x="{left + bar_width + 7:.1f}" '
            f'y="{y + 13}" '
            f'class="value">'
            f"{display_value}"
            f"</text>"
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {width} {height}" '
        f'role="img" '
        f'aria-label="{escape(axis_label, quote=True)} chart">'
        '<style>'
        "text{font:15px system-ui,sans-serif;font-weight:600;fill:#344054}"
        ".label{fill:#667085}"
        ".value{font-weight:600}"
        "</style>"
        f'<text x="{left}" y="18" class="label">'
        f"{escape(axis_label)}"
        "</text>"
        f"{''.join(rows)}"
        "</svg>"
    )


def _horizontal_bar_chart(
    values: dict[str, float],
    axis_label: str,
    color: str,
    decimal: bool = False,
) -> str:

    # Give column labels and bars more room in the wide dashboard cards.
    width = 1000
    left = 270
    right = 70

    row_height = 34

    height = max(
        140,
        70 + row_height * len(values),
    )

    max_value = max(
        values.values(),
        default=1,
    ) or 1

    plot_width = width - left - right

    rows = []

    for index, (label, value) in enumerate(values.items()):

        y = 42 + index * row_height

        bar_width = max(
            2,
            plot_width * float(value) / max_value,
        )

        display_value = (
            f"{float(value):.2f}"
            if decimal
            else str(int(value))
        )

        rows.append(
            f'<text x="{left - 10}" '
        f'y="{y + 18}" '
            f'text-anchor="end" '
            f'class="label">'
            f"{escape(label)}"
            f"</text>"
            f'<rect x="{left}" '
            f'y="{y}" '
            f'width="{bar_width:.1f}" '
        f'height="21" '
            f'rx="5" '
            f'fill="{color}"/>'
            f'<text x="{left + bar_width + 8:.1f}" '
        f'y="{y + 19}" '
            f'class="value">'
            f"{display_value}"
            f"</text>"
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {width} {height}" '
        f'role="img" '
        f'aria-label="{escape(axis_label, quote=True)} chart">'
        '<style>'
        "text{font:23px system-ui,sans-serif;font-weight:600;fill:#344054}"
        ".label{fill:#667085}"
        ".value{font-weight:600}"
        "</style>"
        f'<text x="{left}" y="28" class="label">'
        f"{escape(axis_label)}"
        "</text>"
        f"{''.join(rows)}"
        "</svg>"
    )


# =============================================================
# DONUT CHART
# =============================================================


def _donut_chart(
    values: dict[str, int],
    title: str,
) -> str:

    width = 760
    height = 360

    cx = 180
    cy = 180
    radius = 105
    inner_radius = 58

    total = sum(values.values())

    if total <= 0:
        return ""

    palette = [
        "#668a76",
        "#7188a6",
        "#d97757",
        "#8b7aa8",
        "#c58b55",
        "#5d8f9b",
        "#8d9a6a",
        "#9b7080",
    ]

    paths = []
    legend = []

    start_angle = -90

    for index, (label, value) in enumerate(values.items()):

        percentage = value / total

        end_angle = (
            start_angle
            + percentage * 360
        )

        large_arc = 1 if end_angle - start_angle > 180 else 0

        start = _polar_point(
            cx,
            cy,
            radius,
            start_angle,
        )

        end = _polar_point(
            cx,
            cy,
            radius,
            end_angle,
        )

        path = (
            f"M {start[0]:.2f} {start[1]:.2f} "
            f"A {radius} {radius} 0 "
            f"{large_arc} 1 "
            f"{end[0]:.2f} {end[1]:.2f} "
            f"L {cx} {cy} Z"
        )

        color = palette[index % len(palette)]

        paths.append(
            f'<path d="{path}" fill="{color}"/>'
        )

        legend_y = 55 + index * 34

        legend.append(
            f'<rect x="370" y="{legend_y - 11}" '
            f'width="12" height="12" rx="3" '
            f'fill="{color}"/>'
            f'<text x="390" y="{legend_y}" '
            f'class="legend-label">'
            f"{escape(label)}"
            f"</text>"
            f'<text x="700" y="{legend_y}" '
            f'text-anchor="end" class="legend-value">'
            f"{percentage * 100:.1f}%"
            f"</text>"
        )

        start_angle = end_angle

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {width} {height}" '
        f'role="img" '
        f'aria-label="{escape(title, quote=True)}">'
        '<style>'
        "text{font:15px system-ui,sans-serif;font-weight:600;fill:#344054}"
        ".legend-label{fill:#667085}"
        ".legend-value{font-weight:600}"
        "</style>"
        f"{''.join(paths)}"
        f'<circle cx="{cx}" cy="{cy}" '
        f'r="{inner_radius}" fill="white"/>'
        f'<text x="{cx}" y="{cy - 5}" '
        f'text-anchor="middle" '
        f'font-size="19" font-weight="700">'
        f"{total:,}"
        f"</text>"
        f'<text x="{cx}" y="{cy + 17}" '
        f'text-anchor="middle" class="legend-label">'
        "total"
        "</text>"
        f"{''.join(legend)}"
        "</svg>"
    )


def _polar_point(
    cx: float,
    cy: float,
    radius: float,
    angle: float,
) -> tuple[float, float]:

    radians = np.deg2rad(angle)

    return (
        cx + radius * np.cos(radians),
        cy + radius * np.sin(radians),
    )


# =============================================================
# LINE CHART
# =============================================================


def _line_chart(
    points: list[tuple[str, float]],
    x_label: str,
    y_label: str,
) -> str:

    width = 820
    height = 380

    left = 70
    right = 30
    top = 35
    bottom = 70

    plot_width = width - left - right
    plot_height = height - top - bottom

    values = [value for _, value in points]

    min_value = min(values)
    max_value = max(values)

    if min_value == max_value:
        max_value += 1
        min_value -= 1

    def x_position(index: int) -> float:
        if len(points) == 1:
            return left

        return (
            left
            + index
            * plot_width
            / (len(points) - 1)
        )

    def y_position(value: float) -> float:
        return (
            top
            + (
                max_value - value
            )
            / (
                max_value - min_value
            )
            * plot_height
        )

    polyline = " ".join(
        f"{x_position(i):.1f},{y_position(value):.1f}"
        for i, (_, value) in enumerate(points)
    )

    # Show a limited number of x-axis labels.
    label_count = min(8, len(points))

    label_indexes = np.linspace(
        0,
        len(points) - 1,
        label_count,
        dtype=int,
    )

    x_labels = []

    for index in sorted(set(label_indexes)):

        x = x_position(index)
        label = points[index][0]

        x_labels.append(
            f'<text x="{x:.1f}" '
            f'y="{height - 25}" '
            f'text-anchor="middle" '
            f'class="axis-label">'
            f"{escape(label)}"
            f"</text>"
        )

    # Simple horizontal grid lines.
    grid = []

    for i in range(5):

        y = (
            top
            + i * plot_height / 4
        )

        value = (
            max_value
            - i
            * (
                max_value - min_value
            )
            / 4
        )

        grid.append(
            f'<line x1="{left}" '
            f'y1="{y:.1f}" '
            f'x2="{width - right}" '
            f'y2="{y:.1f}" '
            f'class="grid"/>'
            f'<text x="{left - 10}" '
            f'y="{y + 4:.1f}" '
            f'text-anchor="end" '
            f'class="axis-label">'
            f"{value:.2f}"
            f"</text>"
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {width} {height}" '
        f'role="img" '
        f'aria-label="{escape(y_label, quote=True)} over time">'
        '<style>'
        "text{font:15px system-ui,sans-serif;font-weight:600;fill:#344054}"
        ".axis-label{fill:#667085}"
        ".grid{stroke:#e6e9ed;stroke-width:1}"
        "</style>"
        f"{''.join(grid)}"
        f'<polyline points="{polyline}" '
        f'fill="none" '
        f'stroke="#4f7d72" '
        f'stroke-width="3" '
        f'stroke-linecap="round" '
        f'stroke-linejoin="round"/>'
        f"{''.join(x_labels)}"
        f'<text x="{left}" y="20" '
        f'class="axis-label">'
        f"{escape(y_label)}"
        "</text>"
        f"</svg>"
    )


# =============================================================
# SCATTER / CORRELATION CHART
# =============================================================


def _scatter_chart(
    points: list[tuple[float, float]],
    x_label: str,
    y_label: str,
    correlation: float,
) -> str:

    width = 820
    height = 430

    left = 75
    right = 35
    top = 50
    bottom = 65

    plot_width = width - left - right
    plot_height = height - top - bottom

    xs = [point[0] for point in points]
    ys = [point[1] for point in points]

    min_x = min(xs)
    max_x = max(xs)
    min_y = min(ys)
    max_y = max(ys)

    if min_x == max_x:
        max_x += 1
        min_x -= 1

    if min_y == max_y:
        max_y += 1
        min_y -= 1

    def x_position(value: float) -> float:
        return (
            left
            + (
                value - min_x
            )
            / (
                max_x - min_x
            )
            * plot_width
        )

    def y_position(value: float) -> float:
        return (
            top
            + (
                max_y - value
            )
            / (
                max_y - min_y
            )
            * plot_height
        )

    circles = []

    for x_value, y_value in points:
        circles.append(
            f'<circle cx="{x_position(x_value):.1f}" '
            f'cy="{y_position(y_value):.1f}" '
            f'r="3.5" '
            f'fill="#668a76" '
            f'fill-opacity="0.55"/>'
        )

    grid = []

    for i in range(5):

        y = (
            top
            + i * plot_height / 4
        )

        value = (
            max_y
            - i
            * (
                max_y - min_y
            )
            / 4
        )

        grid.append(
            f'<line x1="{left}" '
            f'y1="{y:.1f}" '
            f'x2="{width - right}" '
            f'y2="{y:.1f}" '
            f'class="grid"/>'
            f'<text x="{left - 10}" '
            f'y="{y + 4:.1f}" '
            f'text-anchor="end" '
            f'class="axis-label">'
            f"{value:.2f}"
            f"</text>"
        )

    for i in range(5):

        x = (
            left
            + i * plot_width / 4
        )

        value = (
            min_x
            + i
            * (
                max_x - min_x
            )
            / 4
        )

        grid.append(
            f'<line x1="{x:.1f}" '
            f'y1="{top}" '
            f'x2="{x:.1f}" '
            f'y2="{height - bottom}" '
            f'class="grid"/>'
            f'<text x="{x:.1f}" '
            f'y="{height - bottom + 25}" '
            f'text-anchor="middle" '
            f'class="axis-label">'
            f"{value:.2f}"
            f"</text>"
        )

    correlation_label = (
        "strong positive"
        if correlation >= 0.7
        else "moderate positive"
        if correlation >= 0.3
        else "weak positive"
        if correlation > 0
        else "strong negative"
        if correlation <= -0.7
        else "moderate negative"
        if correlation <= -0.3
        else "weak negative"
        if correlation < 0
        else "little linear relationship"
    )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {width} {height}" '
        f'role="img" '
        f'aria-label="{escape(x_label, quote=True)} versus {escape(y_label, quote=True)}">'
        '<style>'
        "text{font:15px system-ui,sans-serif;font-weight:600;fill:#344054}"
        ".axis-label{fill:#667085}"
        ".grid{stroke:#e6e9ed;stroke-width:1}"
        ".correlation{font-weight:700}"
        "</style>"
        f"{''.join(grid)}"
        f"{''.join(circles)}"
        f'<text x="{left}" y="22" '
        f'class="correlation">'
        f"Pearson r = {correlation:.3f} · "
        f"{correlation_label}"
        f"</text>"
        f'<text x="{width / 2}" '
        f'y="{height - 10}" '
        f'text-anchor="middle" '
        f'class="axis-label">'
        f"{escape(x_label)}"
        "</text>"
        f'<text x="16" y="{height / 2}" '
        f'text-anchor="middle" '
        f'transform="rotate(-90 16 {height / 2})" '
        f'class="axis-label">'
        f"{escape(y_label)}"
        "</text>"
        "</svg>"
    )


# =============================================================
# TEXT HELPER
# =============================================================


def _short(
    value: str,
    length: int,
) -> str:

    return (
        value
        if len(value) <= length
        else value[: length - 1] + "…"
    )
