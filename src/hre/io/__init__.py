"""File boundary. Treat empty team as a department leaf."""

import hashlib
import math
import os
from pathlib import Path

import pandas as pd
import yaml

from hre import ROOT


def shift(month, delta):
    y, m = divmod(int(month[:4]) * 12 + int(month[5:7]) - 1 + delta, 12)
    return f"{y:04}-{m + 1:02}"


def gap(a, b):
    return (int(a[:4]) - int(b[:4])) * 12 + int(a[5:7]) - int(b[5:7])


def config(path=None):
    base = ROOT / "configs"

    def load(file):
        return yaml.safe_load(file.read_text())

    c = load(base / "demo.yaml")
    if path:
        path = Path(path)
        if path.resolve() != (base / "demo.yaml").resolve():
            for field in ("synthetic", "roles", "promotions"):
                c.pop(field, None)
            c.update(load(path))

    def get(name):
        rel = Path(name + ".yaml")
        return load(
            path.parent / rel if path and (path.parent / rel).exists() else base / rel
        )

    for name in ["scenarios", "comp"]:
        if name not in c:
            c[name] = get(name)
    if "benchmark" not in c:
        c["benchmark"] = get("benchmarks/" + c["stage"])[c["stage"]]
    if not c["ramp"] or not all(0 <= x <= 1 for x in c["ramp"]) or c["ramp"][-1] != 1:
        raise ValueError(f"{path} row 1 column ramp: expected fractions ending in 1")
    return c


def read(path):
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".csv":
        frame = pd.read_csv(path, dtype=str, keep_default_na=False)
    elif ext == ".xlsx":
        frame = pd.read_excel(path, dtype=str, keep_default_na=False)
    elif ext == ".json":
        frame = pd.read_json(path, dtype=False, convert_dates=False)
    else:
        raise ValueError(f"{path} row 1 column format: use CSV, XLSX or JSON")
    return frame.fillna("")


def write(frame, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix == ".json":
        frame.to_json(path, orient="records", indent=2)
    elif path.suffix == ".xlsx":
        frame.to_excel(path, index=False, engine="openpyxl")
    elif path.suffix == ".csv":
        frame.to_csv(path, index=False)
    else:
        raise ValueError(f"{path} row 1 column format: use CSV, XLSX or JSON")


ORG_COLS = "company division department role level country"
EMP = ORG_COLS + " employee_id track currency start_date base variable employment_type"
SCHEMA = {
    "drivers": "month driver value",
    "history": "month employee_id local fx",
    "fx": "month currency rate",
    "contractors": "month company division department country currency spend",
    "overrides": "month role value",
    "realization": "month role value",
    "actuals": "month employee_id company division department role level country currency local fx",
}
SAFE = set((EMP + " team status end_date expected_start headcount avg_comp").split())


def scrub(source, out, salt=None, mapping=None):
    salt = salt or os.getenv("HRE_SALT")
    if not salt:
        raise ValueError("Supply --salt or HRE_SALT")
    df = read(source)
    if "employee_id" not in df or (df.employee_id == "").any():
        raise ValueError(f"{source} row 2 column employee_id: ID required")
    if mapping and Path(mapping).resolve() in (
        Path(out).resolve(),
        Path(source).resolve(),
    ):
        raise ValueError("Use a separate mapping path")
    ids = df.employee_id.astype(str)
    anon = ids.map(
        lambda x: hashlib.sha256((salt + "\0" + x).encode()).hexdigest()[:20]
    )
    analytical = SAFE | set(
        "month local fx cash fte ytd capacity base_cash variable_cash tax benefits".split()
    )
    write(df[[k for k in df if k in analytical]].assign(employee_id=anon), out)
    if mapping:
        write(
            pd.DataFrame(dict(original=ids, employee_id=anon)).drop_duplicates(),
            mapping,
        )


def table(directory, name, required=True):
    files = [
        p
        for p in Path(directory).glob(name + ".*")
        if p.suffix.lower() in (".json", ".xlsx", ".csv")
    ]
    if not files and not required:
        return []
    if len(files) != 1:
        raise ValueError(f"{directory}/{name} row 1 column file: expected one table")
    path = files[0]
    return parse(read(path), path, name, required)


def parse(df, path, name, required=True, first=2):
    bucket = name == "roster" and "headcount" in df
    fields = (
        (ORG_COLS + " headcount avg_comp" if bucket else EMP)
        if name == "roster"
        else SCHEMA[name]
    )
    if name == "roster" and not bucket and "status" not in df and "end_date" not in df:
        fields += " status"

    def error(col, why):
        raise ValueError(f"{path} row {n} column {col}: {why}")

    n = 1
    for col in fields.split():
        if col not in df:
            error(col, "missing header")
    if required and df.empty:
        n = 2
        error(fields.split()[0], "empty table")
    rows = df.to_dict("records")
    seen = set()
    for n, r in enumerate(rows, first):
        for k in fields.split():
            if not str(r[k]).strip():
                error(k, "required")
        for key in ("company", "division", "department", "team", "role"):
            if key in r and any(ch in str(r[key]) for ch in ("/", "|")):
                error(key, "reserved hierarchy separator")
        if name in ("actuals", "history"):
            r["employee_id"] = str(r["employee_id"])
            for component in ("base_cash", "variable_cash", "tax", "benefits"):
                if r.get(component, "") == "":
                    r.pop(component, None)
                else:
                    try:
                        r[component] = float(r[component])
                    except (ValueError, TypeError):
                        error(component, "expected numeric monthly USD")
                    if not math.isfinite(r[component]):
                        error(component, "expected finite amount")
        for k in ("month", "start_date", "end_date", "expected_start"):
            if r.get(k):
                try:
                    r[k] = pd.Timestamp(r[k]).strftime("%Y-%m")
                except (ValueError, TypeError):
                    error(k, "invalid date")
        for k in (
            "value rate base variable headcount avg_comp spend local fx fte ytd".split()
        ):
            if k in r:
                try:
                    v = float(r[k])
                except (ValueError, TypeError):
                    error(k, "expected a number")
                if (
                    not math.isfinite(v)
                    or v < 0
                    or (k in ("fx", "rate", "headcount") and v == 0)
                ):
                    error(k, "invalid amount")
                r[k] = v
        if "level" in r and r["level"] not in [f"L{x}" for x in range(1, 8)]:
            error("level", "use L1 to L7")
        if r.get("track", "IC") not in ("IC", "Manager"):
            error("track", "use IC or Manager")
        r.setdefault("team", "")
        if bucket:
            if not r["headcount"].is_integer():
                error("headcount", "expected integer")
            r.update(
                base=r["avg_comp"],
                employee_id=f"group{n}",
                currency=r.get("currency")
                or {"UK": "GBP", "IN": "INR", "DE": "EUR"}.get(r["country"], "USD"),
            )
            for k, v in dict(
                start_date="2000-01", track="IC", variable=0, employment_type="FTE"
            ).items():
                r.setdefault(k, v)
        if name == "roster":
            r.setdefault("status", "active")
            r["employee_id"] = str(r["employee_id"])
            if r.get("end_date") and r["end_date"] <= r["start_date"]:
                error("end_date", "must follow start month")
            if r["status"] in ("open", "signed") and not r.get("expected_start"):
                r["expected_start"] = r["start_date"]
            if r["status"] in ("inactive", "terminated") and not r.get("end_date"):
                error("end_date", "required for leavers")
        keys = {
            "roster": ["employee_id"],
            "fx": ["month", "currency"],
            "drivers": ["month", "driver", "scope"],
            "overrides": ["month", "role"],
            "realization": ["month", "role"],
            "actuals": ["month", "employee_id"],
            "history": ["month", "employee_id"],
        }.get(name)
        if keys:
            key = tuple(r.get(x, "") for x in keys)
            if key in seen:
                error(keys[-1], "duplicate key")
            seen.add(key)
    if bucket:
        # Row numbers remain available for validation, but never become business IDs.
        rows.sort(
            key=lambda r: tuple(
                str(r.get(k, "")) for k in sorted(SAFE - {"employee_id"})
            )
        )
        for i, r in enumerate(rows, 1):
            r["employee_id"] = f"group{i:06}"
    if name == "roster":
        if len({row["company"] for row in rows}) > 1:
            error("company", "one company per plan")
        return [{k: v for k, v in row.items() if k in SAFE} for row in rows]
    return rows


def inputs(folder):
    tables = {
        k: table(folder, k, k in ["roster", "drivers", "fx"])
        for k in ["roster", "drivers", "fx", "contractors", "overrides"]
    }
    history = table(folder, "history", False)
    if history:
        tables["history"] = history
    fx = {(r["month"], r["currency"]) for r in tables["fx"]}
    for name in ("roster", "contractors"):
        for n, r in enumerate(tables[name], 2):
            for month in (
                [r["month"]]
                if name == "contractors"
                else {d["month"] for d in tables["drivers"]}
            ):
                if (month, r["currency"]) not in fx:
                    raise ValueError(
                        f"{folder}/{name} row {n} column currency: missing FX for {r['currency']} {month}"
                    )
    return tables


def generate(
    driver, start, value, months, annual=0.0, monthly=None, seasonality=None, scope=""
):
    if months < 1 or value < 0 or annual < -1:
        raise ValueError("Invalid months, value or annual growth")
    rate = (1 + annual) ** (1 / 12) - 1 if monthly is None else monthly
    factors = seasonality or [1] * 12
    if len(factors) != 12 or rate < -1 or min(factors) < 0:
        raise ValueError("Invalid growth or seasonality")
    return [
        dict(
            month=m,
            driver=driver,
            value=value * (1 + rate) ** i * factors[int(m[5:]) - 1],
            scope=scope,
        )
        for i in range(months)
        if (m := shift(start, i))
    ]
