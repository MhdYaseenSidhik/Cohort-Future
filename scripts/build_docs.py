#!/usr/bin/env python3
"""Write public/data/SCHEMA.md and public/data/manifest.json (last) from scripts/sources.json, scripts/contract.md and raw/checks.json."""
import json, os, datetime, sys

ROOT = "Cohort-Future"
OUT = os.path.join(ROOT, "public/data")
src = json.load(open(os.path.join(ROOT, "scripts/sources.json")))
ck = json.load(open("raw/checks.json"))
contract = open(os.path.join(ROOT, "scripts/contract.md")).read()
now = sys.argv[1] if len(sys.argv) > 1 else datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
checks = ck["checks"]
DS = src["datasets"]

FILES = [  # file, dataset key, grain, description
    ("dims.json", "dims", "one row per dimension value", "Plant, material groups (with base unit), material types, criticality, movement classes, inventory statuses."),
    ("kpis.json", "kpis", "kpi_code x month x plant (HZL_DEMO_01 and the ALL_PLANTS portfolio row)", "Inventory KPIs and monthly trends, including slow-moving, non-moving and obsolete stock."),
    ("inventory_summary.json", "inventory_summary", "material group x type x unit x criticality x movement class x status x ABC", "Stock quantity (primary, per unit) and value in INR (secondary)."),
    ("materials.json", "materials", "material x plant", "Per-material stock, status, cover and planning parameters."),
    ("reorder.json", "reorder", "one reorder recommendation", "What to reorder, with priority, quantity, value and reason."),
    ("plan_vs_actual.json", "plan_vs_actual", "month x group x type x shutdown-driven flag", "Plan versus actual PO and GR spend in INR."),
    ("shutdowns.json", "shutdowns", "one shutdown event", "Planned shutdown calendar (history and planned events) for the plant."),
    ("consumption_daily.json", "consumption_daily", "material x plant x day (dense spine)", "Daily net consumption quantity per material, with its unit."),
]
SECTIONS = {
 "dims.json": ["The plant list holds real plants only (HZL_DEMO_01); ALL_PLANTS is excluded.", "Material types in scope are ZSPR and ZSPN."],
 "kpis.json": ["25 KPI codes for `HZL_DEMO_01` (1,046 rows) and the same for the `ALL_PLANTS` portfolio row (1,046 rows), 2,092 in total: the file keeps ALL_PLANTS on purpose, as the contract says. 11 codes cover 48 months (2022-01 to 2025-12); 14 codes (trailing-window KPIs such as days on hand, turnover and the slow, non-moving and obsolete KPIs) start in 2022-12 and cover 37 months.",
               "Unit consistency: every kpi_code carries exactly one unit (INR, QTY, PCT, DAYS, RATIO or COUNT). Ratios, percentages and days are never summed.",
               "Value and share KPIs for slow-moving, non-moving and obsolete stock exist from 2022-12 and are 0 in every month (see Data limits).",
               "`CONSUMPTION_QTY` and `GROSS_INVENTORY_QTY` are the source's own totals across materials whose base units differ (EA, SET, L); the dashboard shows them as the source's figure and per-unit views come from consumption_daily.json and materials.json.",
               "Reconciles: CONSUMPTION_QTY for HZL_DEMO_01 equals the monthly sum of consumption_daily.json in all 48 months (max abs difference 0.0); GROSS_INVENTORY_VALUE_INR in 2025-12 equals the sum of materials.json value_inr."],
 "inventory_summary.json": ["Quantities are never added across units: each row carries `uom`; totals must be taken per unit.", "Reconciles with materials.json: 50 materials, value INR equal to the cent."],
 "materials.json": ["One row per material (50), one unit per material (checked); storage locations are summed, planning parameters take the MAX over storage locations.", "Reconciles with inventory_summary.json (quantity per unit and value) and with the KPI gross inventory value in 2025-12."],
 "reorder.json": ["18 recommendations, all with unit EA; priority HIGH 6, MEDIUM 4, LOW 8. `reason` is the source's own text.", "Every material appears in materials.json."],
 "plan_vs_actual.json": ["Months 2024-01 to 2025-12. `varianceInr = planValueInr - actualPoValueInr` (verified on every row, max deviation 0.000000); `variancePct` is null where the plan is 0 (75 rows).", "Values are INR only; rows are per group and type, the unit column (`uom`) is the group's base unit."],
 "shutdowns.json": ["10 events, 122 shutdown days; two are PLANNED for the next 365 days (SD0049 2026-03-20 to 2026-04-03, SD0050 2026-09-16 to 2026-09-23). `days` equals end - start + 1 on every row."],
 "consumption_daily.json": ["Dense spine: 50 materials x 1,461 days (2022-01-01 to 2025-12-31) = 73,050 rows, no duplicate material-day, days without movements are 0.",
                            "Net consumption = issues 261 minus reversals 262. The file has `uom: null` at the top because the materials use three units; each row carries its own `uom`. Never add quantities across units: EA 21,729,652; L 946,676; SET 948,007 over the whole history.",
                            "Independent reconciliation (separate query over the three movement partitions, same filters): total 23,624,335 net, first day 15,327, last day 18,962, 50 materials, 1,461 days. All equal the file."],
}


def block(title, lines):
    return "\n".join(["### " + title] + ["- " + l for l in lines]) + "\n"


md = ["# Plant 1 (HZL_DEMO_01) inventory data: schema, SQL and checks", "",
      "Source: Neon `neondb` (schema `public`) read through Context Flow only (integration `%s`). Material scope: `ZSPR` and `ZSPN`. Plant: `HZL_DEMO_01` (from `dim_plant`). Data as of **%s**. Generated %s." % (src["integrationId"], ck["asOf"], now), "",
      "> **Disclaimer (from `inventory_kpi_monthly`):** " + ck["disclaimer"], "",
      "Quantity is the primary measure and always carries its unit (`uom`); INR is secondary. Quantities in different units (EA, SET, L) are never added together.",
      "Backcast: `is_backcast_period = 'Y'` count is 0 in the three movement partitions for this plant, so `backcastIncluded` is false.", "",
      "## Files", "", "| File | Rows | Grain | Contents |", "|---|---|---|---|"]
for f, k, grain, desc in FILES + [("forecast.json", None, "placeholder", "No forecast has been run yet (written by the forecast ticket).")]:
    rows = checks.get(f, {}).get("rows")
    if f == "dims.json": rows = checks[f]["rows"]
    if f == "forecast.json": rows = 0
    md.append("| `%s` | %s | %s | %s |" % (f, rows, grain, desc))
md += ["", "## Per-file SQL and checks", ""]
for f, k, grain, desc in FILES:
    d = DS[k]
    md += ["## `%s`" % f, "", desc, "", "- Grain: " + grain, "- Context Flow sync `%s`, asset `%s`" % (d["syncId"], d["assetId"]), "- Checks:"]
    md += ["  - " + l for l in SECTIONS[f]]
    md += ["", "SQL:", "", "```sql", d["sql"], "```", ""]
md += ["## Data limits", "",
       "- Slow-moving, non-moving and obsolete stock are 0 in every month and in the current stock: all 50 materials have `movement_class = ACTIVE` and the KPIs are 0 from 2022-12 to 2025-12. The data cannot show any slow, non-moving or obsolete stock for Plant 1; the dashboard should say so rather than hide the KPIs.",
       "- `variance_pct` is null where the plan value is 0 (75 rows).",
       "- Inventory status, ABC/XYZ and cover are a single snapshot (as of the date above), not a time series; the monthly trend comes from kpis.json.",
       "- Planned shutdown days inside the forecast period come from `dim_shutdown_event` (SD0049, SD0050); the forecast itself is delivered by the forecast ticket.",
       "", "## Reproduce", "", "`python3 scripts/build_data.py` then `python3 scripts/build_docs.py` rebuild every file from the Context Flow CSV results; `scripts/sources.json` lists the sync, asset and SQL of each.", "",
       contract]
open(os.path.join(OUT, "SCHEMA.md"), "w").write("\n".join(md))

files = []
for f, k, grain, desc in FILES:
    d = DS[k]
    files.append({"name": f, "rows": checks[f]["rows"] if f != "dims.json" else checks[f]["rows"], "generatedAt": now,
                  "source": {"integrationId": src["integrationId"], "syncId": d["syncId"], "assetId": d["assetId"], "sql": d["sql"]}})
files.append({"name": "forecast.json", "rows": 0, "generatedAt": now,
              "source": {"integrationId": src["integrationId"], "syncId": None, "assetId": None, "sql": None}})
manifest = {"schemaVersion": 4, "generatedAt": now, "asOf": ck["asOf"], "disclaimer": ck["disclaimer"], "backcastIncluded": False,
            "scope": {"plantId": "HZL_DEMO_01", "materialTypes": ["ZSPR", "ZSPN"], "source": "neon:neondb via Context Flow"},
            "files": files, "forecast": None}
json.dump(manifest, open(os.path.join(OUT, "manifest.json"), "w"), indent=1)
print("ok", len(files), "files")
