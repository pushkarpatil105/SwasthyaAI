"""Audit every CSV in data/raw without changing the source data."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_DIR / "data" / "raw"
RESULTS_DIR = PROJECT_DIR / "results"
TARGET_NAMES = {"outcome", "result", "target", "label", "diagnosis"}


def json_value(value):
    """Convert pandas/numpy values to values JSON can store."""
    if pd.isna(value):
        return None
    if isinstance(value, (np.integer, np.floating)):
        return value.item()
    return str(value) if not isinstance(value, (str, int, float, bool)) else value


def choose_target(frame: pd.DataFrame) -> str | None:
    for column in frame.columns:
        if column.strip().lower() in TARGET_NAMES:
            return column
    return None


def audit_csv(path: Path) -> dict:
    frame = pd.read_csv(path)
    target = choose_target(frame)
    report = {
        "file": str(path.relative_to(PROJECT_DIR)),
        "rows": int(frame.shape[0]),
        "columns": int(frame.shape[1]),
        "column_names": list(frame.columns),
        "dtypes": {column: str(dtype) for column, dtype in frame.dtypes.items()},
        "missing_values": {column: int(count) for column, count in frame.isna().sum().items()},
        "duplicate_rows": int(frame.duplicated().sum()),
        "target_column": target,
        "target_distribution": {},
        "numeric_ranges": {},
        "categorical_values": {},
        "suspicious_relationships": [],
        "notes": [],
    }
    if target is None:
        report["notes"].append("No conventional target column name was found; this CSV was not selected for training.")
        return report

    target_values = frame[target]
    report["target_distribution"] = {
        str(json_value(label)): int(count)
        for label, count in target_values.value_counts(dropna=False).items()
    }
    non_missing_target = target_values.dropna()
    classes = list(non_missing_target.unique())
    target_encoded = pd.Series(pd.factorize(target_values)[0], index=frame.index).replace(-1, np.nan)

    for column in frame.columns:
        if column == target:
            continue
        series = frame[column]
        if pd.api.types.is_numeric_dtype(series):
            report["numeric_ranges"][column] = {
                "overall": {"min": json_value(series.min()), "max": json_value(series.max())},
                "by_target": {
                    str(json_value(label)): {
                        "min": json_value(series[target_values == label].min()),
                        "max": json_value(series[target_values == label].max()),
                    }
                    for label in classes
                },
            }
            usable = pd.concat([series, target_encoded], axis=1).dropna()
            if len(usable) > 2 and usable.iloc[:, 0].nunique() > 1 and usable.iloc[:, 1].nunique() == 2:
                correlation = float(usable.iloc[:, 0].corr(usable.iloc[:, 1]))
                if abs(correlation) >= 0.90:
                    report["suspicious_relationships"].append(
                        f"{column}: absolute Pearson correlation with encoded target is {abs(correlation):.3f}."
                    )
            if len(classes) == 2:
                first = series[target_values == classes[0]].dropna()
                second = series[target_values == classes[1]].dropna()
                if not first.empty and not second.empty and (first.max() < second.min() or second.max() < first.min()):
                    report["suspicious_relationships"].append(
                        f"{column}: class ranges do not overlap ({classes[0]} {first.min()}–{first.max()}, "
                        f"{classes[1]} {second.min()}–{second.max()})."
                    )
        else:
            values = [json_value(value) for value in series.drop_duplicates().head(30)]
            report["categorical_values"][column] = {
                "unique_count_including_missing": int(series.nunique(dropna=False)),
                "example_values_up_to_30": values,
            }

        # A feature is an exact proxy if each observed feature value always has one target label.
        paired = frame[[column, target]].dropna()
        if not paired.empty and paired[column].nunique() > 1:
            labels_per_value = paired.groupby(column, dropna=False)[target].nunique()
            if labels_per_value.max() == 1 and paired[column].nunique() <= 20:
                report["suspicious_relationships"].append(
                    f"{column}: every observed value maps to one target class (an exact categorical proxy)."
                )
        # Explicitly identify a binary feature that exactly matches a binary target after coding.
        if len(classes) == 2 and series.nunique(dropna=True) == 2 and series.notna().all() and target_values.notna().all():
            feature_codes = pd.factorize(series)[0]
            target_codes = pd.factorize(target_values)[0]
            if np.array_equal(feature_codes, target_codes) or np.array_equal(feature_codes, 1 - target_codes):
                report["suspicious_relationships"].append(
                    f"{column}: binary values exactly match the target (possibly reversed): direct target leakage."
                )

    if report["suspicious_relationships"]:
        report["notes"].append("Suspicious relationships require human review; they do not by themselves prove clinical validity.")
    return report


def write_markdown(audits: list[dict]) -> None:
    lines = ["# Dataset audit", "", "This report is generated from each CSV under `data/raw/`. No source file is modified.", ""]
    for audit in audits:
        lines += [f"## {audit['file']}", "", f"- Shape: {audit['rows']} rows × {audit['columns']} columns", f"- Target candidate: `{audit['target_column']}`", f"- Duplicate rows: {audit['duplicate_rows']}", f"- Missing values: `{json.dumps(audit['missing_values'])}`", f"- Target distribution: `{json.dumps(audit['target_distribution'])}`", "", "### Columns and dtypes", "", "| Column | dtype |", "| --- | --- |"]
        lines += [f"| {column} | {dtype} |" for column, dtype in audit["dtypes"].items()]
        lines += ["", "### Numerical feature ranges", ""]
        if audit["numeric_ranges"]:
            for column, ranges in audit["numeric_ranges"].items():
                class_ranges = "; ".join(
                    f"{label}: {values['min']}–{values['max']}"
                    for label, values in ranges["by_target"].items()
                )
                lines.append(
                    f"- `{column}`: overall {ranges['overall']['min']}–{ranges['overall']['max']}; by target: {class_ranges}."
                )
        else:
            lines.append("- No numeric feature columns.")
        lines += ["", "### Categorical feature values", ""]
        if audit["categorical_values"]:
            for column, values in audit["categorical_values"].items():
                lines.append(
                    f"- `{column}` ({values['unique_count_including_missing']} unique including missing): "
                    f"`{values['example_values_up_to_30']}`"
                )
        else:
            lines.append("- No categorical feature columns.")
        lines += ["", "### Leakage / artificial-pattern checks", ""]
        if audit["suspicious_relationships"]:
            lines += [f"- {item}" for item in audit["suspicious_relationships"]]
        else:
            lines.append("- No rule-based high-risk pattern was found. This is not proof that the data are clinically valid.")
        lines.append("")
    (RESULTS_DIR / "data_audit.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    RESULTS_DIR.mkdir(exist_ok=True)
    csv_paths = sorted(RAW_DIR.rglob("*.csv"))
    if not csv_paths:
        raise FileNotFoundError(f"No CSV files found under {RAW_DIR}")
    audits = [audit_csv(path) for path in csv_paths]
    (RESULTS_DIR / "data_audit.json").write_text(json.dumps(audits, indent=2), encoding="utf-8")
    write_markdown(audits)
    for audit in audits:
        print(f"{audit['file']}: {audit['rows']} rows, {audit['columns']} columns, target={audit['target_column']}")
        for item in audit["suspicious_relationships"]:
            print(f"  WARNING: {item}")
    print(f"Saved audit reports to {RESULTS_DIR}")


if __name__ == "__main__":
    main()
