"""Test: do NASA POWER weather estimates improve port estimates? Same model with and without weather,
scored month by month on data the model has not seen (rolling origin)."""
import json, glob, re, datetime as dt
import numpy as np, pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import make_pipeline

W = pd.read_csv("nasa_power_new_mangalore_daily_2024_2026.csv", parse_dates=["date"]).set_index("date")
W["heavy_rain"] = (W.PRECTOTCORR >= 50).astype(int)
def wx(day, prefix=""):
    out = {}
    for lag in (0, 1):
        r = W.loc[day - pd.Timedelta(days=lag)] if (day - pd.Timedelta(days=lag)) in W.index else None
        for c in ("PRECTOTCORR", "WS10M", "WS10M_MAX", "heavy_rain"):
            out[f"{prefix}{c}_lag{lag}"] = np.nan if r is None else r[c]
    return out
norm = lambda s: re.sub(r"[^A-Z]", "", re.sub(r"\(.*?\)|B\.\s*\d+.*$", "", (s or "").upper()))

reports = {}
for f in glob.glob("../../data/daily_vessel_position_parsed/*.json"):
    d = json.load(open(f)); reports[pd.Timestamp(d["report_date"])] = d
sails = {}
for d in reports.values():
    for m in d.get("movements", []):
        if m.get("event_type") == "sails" and m.get("date"):
            sails.setdefault(norm(m["vessel_name"]), set()).add(pd.Timestamp(m["date"]))

def etd_date(s, rep):
    m = re.match(r"^'?\s*(\d{1,2})\s*[/\\]\s*(\d{1,2})", s or "")
    if not m: return None
    day, mon = int(m.group(1)), int(m.group(2))
    for y in (rep.year, rep.year + 1, rep.year - 1):
        try: c = pd.Timestamp(dt.date(y, mon, day))
        except ValueError: continue
        if -5 <= (c - rep).days <= 40: return c
    return None

# 1. departure slip: ETD stated one day before (or on) the expected day vs the actual sailing day
rows = []
for rep, d in reports.items():
    for r in d.get("berthed", []):
        e = etd_date(r.get("etd"), rep); v = norm(r.get("vessel_name"))
        if e is None or not v or (e - rep).days not in (0, 1): continue
        s = [x for x in sails.get(v, ()) if rep <= x <= rep + pd.Timedelta(days=30)]
        if not s: continue
        cargo = (r.get("cargo") or "").upper()
        grp = "liquid" if re.search(r"CRUDE|OIL|LPG|POL|MS|HSD|ATF|NAPHTHA|GAS|SKO|FO\b|PROPANE|BUTANE|CHEM", cargo) else ("container" if "CONT" in cargo or "TEU" in cargo else "dry")
        rows.append(dict(report=rep, etd=e, slip=(min(s) - e).days, berth=str(r.get("berth_no")).strip().upper()[:4], cargo_group=grp, dow=e.dayofweek, **wx(e)))
slip = pd.DataFrame(rows).drop_duplicates(subset=["etd", "berth", "slip", "cargo_group"])

# 2. daily activity and 3. waiting, per report day
daily = []
for rep, d in sorted(reports.items()):
    mv = [m for m in d.get("movements", []) if m.get("date") == rep.strftime("%Y-%m-%d")]
    daily.append(dict(day=rep, berthings=sum(m["event_type"] == "berths" for m in mv), sailings=sum(m["event_type"] == "sails" for m in mv),
                      waiting=sum(1 for r in d.get("anchorage", []) if (r.get("vessel_name") or "").strip().upper() not in ("", "NIL")),
                      dow=rep.dayofweek, **wx(rep)))
daily = pd.DataFrame(daily).sort_values("day")
daily["waiting_prev"] = daily.waiting.shift(1); daily["moves_prev"] = (daily.berthings + daily.sailings).shift(1)
daily = daily.dropna(subset=["waiting_prev"])

WX = [c for c in slip.columns if c.endswith(("_lag0", "_lag1"))]
def evaluate(df, target, base_num, base_cat, tcol):
    df = df.dropna(subset=WX).copy(); df["month"] = df[tcol].dt.to_period("M")
    res = {"base": [], "wx": [], "naive": []}; ys = []
    months = sorted(df.month.unique())
    for m in months[3:]:
        tr, te = df[df.month < m], df[df.month == m]
        if len(te) < 5 or len(tr) < 40: continue
        for name, num in (("base", base_num), ("wx", base_num + WX)):
            pre = ColumnTransformer([("c", OneHotEncoder(handle_unknown="ignore"), base_cat), ("n", "passthrough", num)])
            mdl = make_pipeline(pre, Ridge(alpha=1.0)).fit(tr[base_cat + num], tr[target])
            res[name].append(mdl.predict(te[base_cat + num]))
        res["naive"].append(np.full(len(te), tr[target].median())); ys.append(te[target].values)
    y = np.concatenate(ys); mae = {k: np.mean(np.abs(np.concatenate(v) - y)) for k, v in res.items()}
    return len(y), len(months[3:]), mae

out = []
n, k, m = evaluate(slip, "slip", ["dow"], ["berth", "cargo_group"], "etd"); out.append(("Departure slip vs ETD (days)", n, k, m))
for t, num in (("berthings", ["dow", "moves_prev"]), ("sailings", ["dow", "moves_prev"]), ("waiting", ["dow", "waiting_prev"])):
    n, k, m = evaluate(daily, t, num, [], "day"); out.append((f"Daily {t}", n, k, m))
print(f"{'Question':32s} {'tested':>7s} {'months':>6s} {'MAE no-weather':>15s} {'MAE +weather':>13s} {'change':>8s}")
for q, n, k, m in out:
    ch = 100 * (m["wx"] - m["base"]) / m["base"]
    print(f"{q:32s} {n:7d} {k:6d} {m['base']:15.3f} {m['wx']:13.3f} {ch:+7.1f}%")
# plain comparisons
sl = slip.dropna(subset=WX)
print("\nmean slip (days): heavy-rain ETD day", round(sl[sl.heavy_rain_lag0 == 1].slip.mean(), 2), f"(n={int((sl.heavy_rain_lag0 == 1).sum())})", "| other days", round(sl[sl.heavy_rain_lag0 == 0].slip.mean(), 2), f"(n={int((sl.heavy_rain_lag0 == 0).sum())})")
dd = daily.dropna(subset=WX)
for t in ("berthings", "sailings", "waiting"):
    print(f"mean daily {t}: heavy-rain days {dd[dd.heavy_rain_lag0 == 1][t].mean():.2f} (n={int(dd.heavy_rain_lag0.sum())}) | other days {dd[dd.heavy_rain_lag0 == 0][t].mean():.2f}")
print("correlation, daily max wind vs berthings / sailings:", round(dd.WS10M_MAX_lag0.corr(dd.berthings), 2), "/", round(dd.WS10M_MAX_lag0.corr(dd.sailings), 2))
print("slip rows:", len(slip), "| share sailing on ETD day or earlier:", round((slip.slip <= 0).mean() * 100, 1), "%")
