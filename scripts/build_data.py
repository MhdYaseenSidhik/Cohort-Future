#!/usr/bin/env python3
"""Convert the Context Flow query results (CSV in $RAW) into public/data/*.json and checks.json.
Run from the workspace root: python3 Cohort-Future/scripts/build_data.py
"""
import json, os, math
import pandas as pd

RAW = os.environ.get("RAW", "raw")
OUT = os.environ.get("OUT", "Cohort-Future/public/data")
os.makedirs(OUT, exist_ok=True)
PLANT = "HZL_DEMO_01"


def rd(name):
    return pd.read_csv(os.path.join(RAW, name), keep_default_na=False, na_values=[""])


def clean(v):
    if v is None:
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
        return int(v) if False else v
    return v


def rows(df, mapping, compact=False):
    out = []
    for rec in df.to_dict("records"):
        out.append({new: clean(rec[old]) for new, old in mapping})
    return out


def dump(name, obj):
    with open(os.path.join(OUT, name), "w") as f:
        json.dump(obj, f, separators=(",", ":"), ensure_ascii=False)
    return os.path.getsize(os.path.join(OUT, name))


checks = {}
sizes = {}

# ---- dims
d = rd("dims.csv")
disclaimer = d[d.k == "DISCLAIMER"].name.iloc[0]
as_of = d[d.k == "ASOF"].name.iloc[0]
dims = {
    "plants": [{"plantId": r.code, "name": r["name"], "type": r.extra, "region": r.extra2}
               for _, r in d[d.k == "PLANT"].iterrows()],
    "materialGroups": [{"code": r.code, "name": r["name"].replace("_", " ").title(), "uom": r.extra}
                       for _, r in d[d.k == "GROUP"].iterrows()],
    "materialTypes": [{"code": r.code, "name": {"ZSPR": "ZSPR (spare, repairable)", "ZSPN": "ZSPN (spare, non-repairable)"}.get(r.code, r.code)}
                      for _, r in d[d.k == "TYPE"].iterrows()],
    "criticality": [{"code": r.code, "name": r.code.title(), "serviceLevelPct": float(r.extra)}
                    for _, r in d[d.k == "CRITICALITY"].iterrows()],
    "movementClasses": d[d.k == "MOVEMENT_CLASS"].code.tolist(),
    "inventoryStatuses": d[d.k == "INVENTORY_STATUS"].code.tolist(),
}
assert all(p["plantId"] != "ALL_PLANTS" for p in dims["plants"])
sizes["dims.json"] = dump("dims.json", dims)
checks["dims.json"] = {"rows": len(dims["plants"]) + len(dims["materialGroups"]) + len(dims["materialTypes"]) + len(dims["criticality"]),
                       "plants": [p["plantId"] for p in dims["plants"]], "asOf": as_of}

# ---- kpis
CAT = {
 "ACTIVE_VALUE_INR": ("Active stock value", "INR", "neutral", "Value of stock that is still moving (not slow, non-moving or obsolete)."),
 "AVG_INVENTORY_VALUE_12M_INR": ("Average inventory value, 12 months", "INR", "neutral", "Average gross inventory value over the trailing 12 months."),
 "CONSUMPTION_QTY": ("Consumption quantity", "QTY", "neutral", "Net quantity issued in the month (issues 261 minus reversals 262), summed across materials."),
 "CONSUMPTION_VALUE_INR": ("Consumption value", "INR", "neutral", "Value of the net quantity issued in the month."),
 "CRITICAL_SPARE_AVAILABILITY_PCT": ("Critical spare availability", "PCT", "higher_is_better", "Share of vital spare lines with demand that were available."),
 "DAYS_ON_HAND": ("Days on hand", "DAYS", "lower_is_better", "Gross inventory divided by average daily consumption."),
 "GROSS_INVENTORY_QTY": ("Gross inventory quantity", "QTY", "neutral", "Total stock quantity at month end, summed across materials."),
 "GROSS_INVENTORY_VALUE_INR": ("Gross inventory value", "INR", "neutral", "Total stock value at month end."),
 "INVENTORY_TURNOVER": ("Inventory turnover", "RATIO", "higher_is_better", "Trailing 12-month consumption value divided by average inventory value."),
 "MAINTENANCE_CONSUMPTION_VALUE_INR": ("Maintenance consumption value", "INR", "neutral", "Value consumed against maintenance orders in the month."),
 "NON_MOVING_SHARE_PCT": ("Non-moving share", "PCT", "lower_is_better", "Non-moving value as a percentage of gross inventory value."),
 "NON_MOVING_VALUE_INR": ("Non-moving stock value", "INR", "lower_is_better", "Value of stock with no consumption in the non-moving window."),
 "OBSOLETE_SHARE_PCT": ("Obsolete share", "PCT", "lower_is_better", "Obsolete value as a percentage of gross inventory value."),
 "OBSOLETE_VALUE_INR": ("Obsolete stock value", "INR", "lower_is_better", "Value of stock classified as obsolete."),
 "ON_ORDER_VALUE_INR": ("On-order value", "INR", "neutral", "Value of open purchase orders at month end."),
 "PR_COUNT": ("Purchase requisitions", "COUNT", "neutral", "Number of purchase requisitions raised in the month."),
 "RECEIPT_VALUE_INR": ("Receipt value", "INR", "neutral", "Value of goods receipts (101 minus 102) in the month."),
 "SHUTDOWN_CONSUMPTION_VALUE_INR": ("Shutdown consumption value", "INR", "neutral", "Value consumed on planned shutdown days in the month."),
 "SLOW_MOVING_SHARE_PCT": ("Slow-moving share", "PCT", "lower_is_better", "Slow-moving value as a percentage of gross inventory value."),
 "SLOW_MOVING_VALUE_INR": ("Slow-moving stock value", "INR", "lower_is_better", "Value of stock with low consumption in the slow-moving window."),
 "STOCKOUT_LINES": ("Stockout lines", "COUNT", "lower_is_better", "Number of stock lines at zero available quantity."),
 "STOCK_LINES": ("Stock lines", "COUNT", "neutral", "Number of material-plant stock lines."),
 "T12M_CONSUMPTION_VALUE_INR": ("Trailing 12-month consumption value", "INR", "neutral", "Consumption value summed over the trailing 12 months."),
 "UNRESTRICTED_INVENTORY_VALUE_INR": ("Unrestricted inventory value", "INR", "neutral", "Value of unrestricted-use stock at month end."),
 "VITAL_LINES_WITH_DEMAND": ("Vital lines with demand", "COUNT", "neutral", "Number of vital-criticality lines with demand in the trailing window."),
}
k = rd("kpis.csv")
assert set(k.kpi_code) == set(CAT), set(k.kpi_code) ^ set(CAT)
uom_by_code = k.groupby("kpi_code").kpi_uom.first().to_dict()
for c, v in CAT.items():
    assert uom_by_code[c] == v[1], (c, uom_by_code[c])
kp = {
    "catalog": [{"code": c, "label": v[0], "uom": v[1], "direction": v[2], "definition": v[3]} for c, v in sorted(CAT.items())],
    "rows": [{"month": r.month, "plantId": r.plant_id, "kpiCode": r.kpi_code, "value": float(r.kpi_value), "scenario": r.scenario}
             for r in k.itertuples()],
}
sizes["kpis.json"] = dump("kpis.json", kp)
checks["kpis.json"] = {"rows": len(kp["rows"]), "codes": len(kp["catalog"]), "plants": sorted(set(k.plant_id)),
                       "monthsRange": [k.month.min(), k.month.max()],
                       "unitConsistency": "each kpi_code carries exactly one kpi_uom (checked)",
                       "slowNonMovingObsoleteAllZero": bool(k[k.kpi_code.isin(["SLOW_MOVING_VALUE_INR", "NON_MOVING_VALUE_INR", "OBSOLETE_VALUE_INR"])].kpi_value.eq(0).all())}

# ---- inventory_summary
s = rd("invsum.csv")
inv = {"asOf": as_of, "rows": rows(s, [("plantId", "plant_id"), ("materialGroup", "material_group"), ("materialType", "material_type"),
                                       ("uom", "uom"), ("criticality", "criticality"), ("movementClass", "movement_class"),
                                       ("inventoryStatus", "inventory_status"), ("abcClass", "abc_class"), ("materials", "materials"),
                                       ("availableQty", "available_qty"), ("valueInr", "value_inr")])}
sizes["inventory_summary.json"] = dump("inventory_summary.json", inv)

# ---- materials
m = rd("materials.csv")
mat = {"asOf": as_of, "rows": rows(m, [("materialId", "material_id"), ("plantId", "plant_id"), ("description", "description"),
                                       ("materialGroup", "material_group"), ("materialType", "material_type"), ("uom", "uom"),
                                       ("criticality", "criticality"), ("abcClass", "abc_class"), ("xyzClass", "xyz_class"),
                                       ("movementClass", "movement_class"), ("inventoryStatus", "inventory_status"),
                                       ("availableQty", "available_qty"), ("valueInr", "value_inr"), ("daysOnHand", "days_on_hand"),
                                       ("daysSinceLastConsumption", "days_since_last_consumption"), ("safetyStockQty", "safety_stock_qty"),
                                       ("reorderPointQty", "reorder_point_qty"), ("maxStockQty", "max_stock_qty"),
                                       ("trailing12mDemandQty", "trailing_12m_demand_qty")])}
sizes["materials.json"] = dump("materials.json", mat)
byu = m.groupby("uom")[["available_qty", "value_inr"]].sum()
sbyu = s.groupby("uom")[["available_qty", "value_inr"]].sum()
checks["materials.json"] = {"rows": len(m), "distinctMaterials": int(m.material_id.nunique()), "oneUomPerMaterial": bool(m.groupby("material_id").uom.nunique().max() == 1),
                            "qtyByUom": {u: float(v) for u, v in byu.available_qty.items()}, "valueInr": float(m.value_inr.sum()),
                            "reconcilesWithInventorySummary": bool((byu - sbyu).abs().max().max() < 0.01),
                            "reconcilesWithKpiGrossInventoryValueAsOf": None}
checks["inventory_summary.json"] = {"rows": len(s), "materialsCount": int(s.materials.sum()), "qtyByUom": {u: float(v) for u, v in sbyu.available_qty.items()},
                                    "valueInr": float(s.value_inr.sum())}
kv = k[(k.plant_id == PLANT) & (k.kpi_code == "GROSS_INVENTORY_VALUE_INR") & (k.month == k.month.max())].kpi_value.iloc[0]
checks["materials.json"]["reconcilesWithKpiGrossInventoryValueAsOf"] = bool(abs(kv - m.value_inr.sum()) < 1)
checks["materials.json"]["kpiGrossInventoryValueLastMonth"] = float(kv)
checks["inventory_summary.json"]["reconcilesWithMaterials"] = bool(abs(s.value_inr.sum() - m.value_inr.sum()) < 1 and s.materials.sum() == len(m))

# ---- reorder
r = rd("reorder.csv")
ro = {"asOf": as_of, "rows": rows(r, [("recommendationId", "recommendation_id"), ("materialId", "material_id"), ("plantId", "plant_id"),
                                      ("materialGroup", "material_group"), ("materialType", "material_type"), ("uom", "uom"),
                                      ("criticality", "criticality"), ("priority", "priority"), ("recommendedPrDate", "recommended_pr_date"),
                                      ("recommendedQty", "recommended_qty"), ("estimatedValueInr", "estimated_value_inr"),
                                      ("availableQty", "available_qty"), ("openPrQty", "open_pr_qty"), ("openPoQty", "open_po_qty"),
                                      ("safetyStockQty", "safety_stock_qty"), ("reorderPointQty", "reorder_point_qty"),
                                      ("reason", "reason"), ("shutdownId", "shutdown_id")])}
sizes["reorder.json"] = dump("reorder.json", ro)
checks["reorder.json"] = {"rows": len(r), "priorityCounts": r.priority.value_counts().to_dict(), "uom": r.uom.unique().tolist(),
                          "recommendedQtyEA": float(r[r.uom == "EA"].recommended_qty.sum()), "estimatedValueInr": float(r.estimated_value_inr.sum()),
                          "allMaterialsInMaterialsFile": bool(set(r.material_id) <= set(m.material_id))}

# ---- plan vs actual
p = rd("planvsactual.csv")
pv = {"rows": rows(p, [("month", "month"), ("plantId", "plant_id"), ("materialGroup", "material_group"), ("materialType", "material_type"),
                       ("uom", "uom"), ("shutdownDriven", "shutdown_driven"), ("planValueInr", "plan_value_inr"),
                       ("actualPoValueInr", "actual_po_value_inr"), ("actualGrValueInr", "actual_gr_value_inr"),
                       ("varianceInr", "variance_inr"), ("variancePct", "variance_pct")])}
sizes["plan_vs_actual.json"] = dump("plan_vs_actual.json", pv)
checks["plan_vs_actual.json"] = {"rows": len(p), "months": [p.month.min(), p.month.max()], "planValueInr": float(p.plan_value_inr.sum()),
                                 "actualPoValueInr": float(p.actual_po_value_inr.sum()), "actualGrValueInr": float(p.actual_gr_value_inr.sum()),
                                 "varianceInr": float(p.variance_inr.sum()), "variancePctNullWhenPlanZero": int(p.variance_pct.isna().sum()),
                                 "planZeroRows": int((p.plan_value_inr == 0).sum()),
                                 "varianceDefinition": "variance_inr = plan_value_inr - actual_po_value_inr (max abs deviation %.6f)" % float(((p.plan_value_inr - p.actual_po_value_inr) - p.variance_inr).abs().max())}

# ---- shutdown calendar
sd = rd("shutdowns.csv")
sh = {"asOf": as_of, "rows": rows(sd, [("shutdownId", "shutdown_id"), ("plantId", "plant_id"), ("startDate", "start_date"), ("endDate", "end_date"),
                                      ("days", "days"), ("status", "status")])}
sizes["shutdowns.json"] = dump("shutdowns.json", sh)
checks["shutdowns.json"] = {"rows": len(sd), "daysTotal": int(sd.days.sum()), "planned": sd[sd.status == "PLANNED"].shutdown_id.tolist(),
                            "range": [sd.start_date.min(), sd.end_date.max()],
                            "daysMatchDates": bool(((pd.to_datetime(sd.end_date) - pd.to_datetime(sd.start_date)).dt.days + 1 == sd.days).all())}

# ---- consumption daily
c = rd("consumption.csv")
c["date"] = c["date"].astype(str)
ndays = (pd.to_datetime(c.date.max()) - pd.to_datetime(c.date.min())).days + 1
nmat = c.material_id.nunique()
assert len(c) == ndays * nmat and not c.duplicated(["material_id", "date"]).any()
cd = {"from": c.date.min(), "to": c.date.max(), "uom": None,
      "rows": [{"date": a, "plantId": b, "materialId": mi, "uom": u, "netConsumption": float(q)}
               for a, b, mi, u, q in zip(c.date, c.plant_id, c.material_id, c.uom, c.net_consumption)]}
sizes["consumption_daily.json"] = dump("consumption_daily.json", cd)
c["month"] = c.date.str[:7]
mq = c.groupby("month").net_consumption.sum()
kq = k[(k.plant_id == PLANT) & (k.kpi_code == "CONSUMPTION_QTY")].set_index("month").kpi_value
checks["consumption_daily.json"] = {"rows": len(c), "days": ndays, "materials": nmat, "rowsEqualMaterialsTimesDays": True, "noDuplicateMaterialDay": True,
                                    "from": c.date.min(), "to": c.date.max(), "totalNetQty": float(c.net_consumption.sum()),
                                    "qtyByUom": {u: float(v) for u, v in c.groupby("uom").net_consumption.sum().items()},
                                    "negativeDays": int((c.net_consumption < 0).sum()),
                                    "kpiConsumptionQtyMonthlyMaxAbsDiff": float((mq - kq).abs().max()),
                                    "firstDayTotal": float(c[c.date == c.date.min()].net_consumption.sum()),
                                    "lastDayTotal": float(c[c.date == c.date.max()].net_consumption.sum())}

# ---- forecast placeholder
fc = {"available": False, "reason": "No forecast has been run yet.", "kind": "forecast", "granularity": "day", "horizons": [],
      "plannedShutdownDays": [], "totals": [], "byPlantDay": [], "byPlantMonth": [], "rows": []}
sizes["forecast.json"] = dump("forecast.json", fc)

with open("raw/checks.json", "w") as f:
    json.dump({"asOf": as_of, "disclaimer": disclaimer, "checks": checks, "sizes": sizes}, f, indent=1, default=str)
print(json.dumps(sizes, indent=1))
print(json.dumps(checks, indent=1, default=str))
