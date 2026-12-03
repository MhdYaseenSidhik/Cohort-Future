# Plant 1 (HZL_DEMO_01) inventory data: schema, SQL and checks

Source: Neon `neondb` (schema `public`) read through Context Flow only (integration `6b098812984d26076b4cfd84`). Material scope: `ZSPR` and `ZSPN`. Plant: `HZL_DEMO_01` (from `dim_plant`). Data as of **2025-12-31**. Generated 2026-12-03T10:30:00Z.

> **Disclaimer (from `inventory_kpi_monthly`):** Simulated POC figure. Not actual Vedanta or Hindustan Zinc performance and not a claim of realised savings.

Quantity is the primary measure and always carries its unit (`uom`); INR is secondary. Quantities in different units (EA, SET, L) are never added together.
Backcast: `is_backcast_period = 'Y'` count is 0 in the three movement partitions for this plant, so `backcastIncluded` is false.

## Files

| File | Rows | Grain | Contents |
|---|---|---|---|
| `dims.json` | 18 | one row per dimension value | Plant, material groups (with base unit), material types, criticality, movement classes, inventory statuses. |
| `kpis.json` | 2092 | kpi_code x month x plant (HZL_DEMO_01 and the ALL_PLANTS portfolio row) | Inventory KPIs and monthly trends, including slow-moving, non-moving and obsolete stock. |
| `inventory_summary.json` | 46 | material group x type x unit x criticality x movement class x status x ABC | Stock quantity (primary, per unit) and value in INR (secondary). |
| `materials.json` | 50 | material x plant | Per-material stock, status, cover and planning parameters. |
| `reorder.json` | 18 | one reorder recommendation | What to reorder, with priority, quantity, value and reason. |
| `plan_vs_actual.json` | 687 | month x group x type x shutdown-driven flag | Plan versus actual PO and GR spend in INR. |
| `shutdowns.json` | 10 | one shutdown event | Planned shutdown calendar (history and planned events) for the plant. |
| `consumption_daily.json` | 73050 | material x plant x day (dense spine) | Daily net consumption quantity per material, with its unit. |
| `forecast.json` | 0 | placeholder | No forecast has been run yet (written by the forecast ticket). |

## Per-file SQL and checks

## `dims.json`

Plant, material groups (with base unit), material types, criticality, movement classes, inventory statuses.

- Grain: one row per dimension value
- Context Flow sync `ceb2c4b0-0b14-41c9-8286-f185047e3c8c`, asset `6b0d84c80cfd49bd705dd397`
- Checks:
  - The plant list holds real plants only (HZL_DEMO_01); ALL_PLANTS is excluded.
  - Material types in scope are ZSPR and ZSPN.

SQL:

```sql
SELECT 'PLANT' AS k, plant_id AS code, plant_name AS name, plant_type AS extra, region_label AS extra2 FROM public.dim_plant WHERE plant_id = 'HZL_DEMO_01' UNION ALL SELECT 'GROUP', material_group, material_group, base_uom, '' FROM public.ref_material_group UNION ALL SELECT DISTINCT 'TYPE', material_type, material_type, '', '' FROM public.dim_material WHERE material_type IN ('ZSPR','ZSPN') UNION ALL SELECT 'CRITICALITY', criticality, criticality, service_level_pct::text, '' FROM public.ref_criticality UNION ALL SELECT DISTINCT 'MOVEMENT_CLASS', movement_class, movement_class, '', '' FROM public.inventory_classification WHERE plant_id = 'HZL_DEMO_01' UNION ALL SELECT DISTINCT 'INVENTORY_STATUS', inventory_status, inventory_status, '', '' FROM public.inventory_classification WHERE plant_id = 'HZL_DEMO_01' UNION ALL SELECT DISTINCT 'DISCLAIMER', 'DISCLAIMER', disclaimer, '', '' FROM public.inventory_kpi_monthly UNION ALL SELECT 'ASOF', 'ASOF', max(as_of_date)::text, '', '' FROM public.inventory_classification WHERE plant_id = 'HZL_DEMO_01'
```

## `kpis.json`

Inventory KPIs and monthly trends, including slow-moving, non-moving and obsolete stock.

- Grain: kpi_code x month x plant (HZL_DEMO_01 and the ALL_PLANTS portfolio row)
- Context Flow sync `ecdca8ce-4a62-4fb5-8ed5-79eda67f8f5c`, asset `6b0d84ea0cfd49bd705dd398`
- Checks:
  - 25 KPI codes for `HZL_DEMO_01` (1,046 rows) and the same for the `ALL_PLANTS` portfolio row (1,046 rows), 2,092 in total: the file keeps ALL_PLANTS on purpose, as the contract says. 11 codes cover 48 months (2022-01 to 2025-12); 14 codes (trailing-window KPIs such as days on hand, turnover and the slow, non-moving and obsolete KPIs) start in 2022-12 and cover 37 months.
  - Unit consistency: every kpi_code carries exactly one unit (INR, QTY, PCT, DAYS, RATIO or COUNT). Ratios, percentages and days are never summed.
  - Value and share KPIs for slow-moving, non-moving and obsolete stock exist from 2022-12 and are 0 in every month (see Data limits).
  - `CONSUMPTION_QTY` and `GROSS_INVENTORY_QTY` are the source's own totals across materials whose base units differ (EA, SET, L); the dashboard shows them as the source's figure and per-unit views come from consumption_daily.json and materials.json.
  - Reconciles: CONSUMPTION_QTY for HZL_DEMO_01 equals the monthly sum of consumption_daily.json in all 48 months (max abs difference 0.0); GROSS_INVENTORY_VALUE_INR in 2025-12 equals the sum of materials.json value_inr.

SQL:

```sql
SELECT posting_month AS month, plant_id, kpi_code, kpi_value, kpi_uom, scenario_label AS scenario FROM public.inventory_kpi_monthly WHERE plant_id IN ('HZL_DEMO_01','ALL_PLANTS') ORDER BY posting_month, plant_id, kpi_code, scenario_label
```

## `inventory_summary.json`

Stock quantity (primary, per unit) and value in INR (secondary).

- Grain: material group x type x unit x criticality x movement class x status x ABC
- Context Flow sync `67365f65-04df-4642-94c7-b7788d85f589`, asset `6b0d85000cfd49bd705dd399`
- Checks:
  - Quantities are never added across units: each row carries `uom`; totals must be taken per unit.
  - Reconciles with materials.json: 50 materials, value INR equal to the cent.

SQL:

```sql
SELECT ic.plant_id, dm.material_group, dm.material_type, g.base_uom AS uom, dm.criticality, ic.movement_class, ic.inventory_status, ic.abc_class, COUNT(DISTINCT ic.material_id) AS materials, SUM(ic.available_qty) AS available_qty, SUM(ic.inventory_value_inr) AS value_inr FROM public.inventory_classification ic JOIN public.dim_material dm ON dm.material_id = ic.material_id JOIN public.ref_material_group g ON g.material_group = dm.material_group WHERE ic.plant_id = 'HZL_DEMO_01' AND dm.material_type IN ('ZSPR','ZSPN') GROUP BY ic.plant_id, dm.material_group, dm.material_type, g.base_uom, dm.criticality, ic.movement_class, ic.inventory_status, ic.abc_class ORDER BY 1,2,3,4,5,6,7,8
```

## `materials.json`

Per-material stock, status, cover and planning parameters.

- Grain: material x plant
- Context Flow sync `5c3e358c-a842-471f-9ceb-caa5770422ad`, asset `6b0d85160cfd49bd705dd39a`
- Checks:
  - One row per material (50), one unit per material (checked); storage locations are summed, planning parameters take the MAX over storage locations.
  - Reconciles with inventory_summary.json (quantity per unit and value) and with the KPI gross inventory value in 2025-12.

SQL:

```sql
SELECT ic.material_id, ic.plant_id, dm.material_description AS description, dm.material_group, dm.material_type, g.base_uom AS uom, dm.criticality, ic.abc_class, ic.xyz_class, ic.movement_class, ic.inventory_status, SUM(ic.available_qty) AS available_qty, SUM(ic.inventory_value_inr) AS value_inr, MAX(ic.days_on_hand) AS days_on_hand, MAX(ic.days_since_last_consumption) AS days_since_last_consumption, MAX(ic.safety_stock_qty) AS safety_stock_qty, MAX(ic.reorder_point_qty) AS reorder_point_qty, MAX(ic.max_stock_qty) AS max_stock_qty, MAX(ic.trailing_12m_demand_qty) AS trailing_12m_demand_qty FROM public.inventory_classification ic JOIN public.dim_material dm ON dm.material_id = ic.material_id JOIN public.ref_material_group g ON g.material_group = dm.material_group WHERE ic.plant_id = 'HZL_DEMO_01' AND dm.material_type IN ('ZSPR','ZSPN') GROUP BY ic.material_id, ic.plant_id, dm.material_description, dm.material_group, dm.material_type, g.base_uom, dm.criticality, ic.abc_class, ic.xyz_class, ic.movement_class, ic.inventory_status ORDER BY ic.material_id
```

## `reorder.json`

What to reorder, with priority, quantity, value and reason.

- Grain: one reorder recommendation
- Context Flow sync `68a12e0e-5142-46fb-8be5-2714330ee095`, asset `6b0d852f0cfd49bd705dd39b`
- Checks:
  - 18 recommendations, all with unit EA; priority HIGH 6, MEDIUM 4, LOW 8. `reason` is the source's own text.
  - Every material appears in materials.json.

SQL:

```sql
SELECT r.recommendation_id, r.material_id, r.plant_id, dm.material_group, dm.material_type, g.base_uom AS uom, dm.criticality, r.priority, to_char(r.recommended_pr_date,'YYYY-MM-DD') AS recommended_pr_date, r.recommended_qty, r.estimated_value_inr, r.available_qty, r.open_pr_qty, r.open_po_qty, r.safety_stock_qty, r.reorder_point_qty, r.recommendation_reason AS reason, r.shutdown_id FROM public.reorder_recommendation r JOIN public.dim_material dm ON dm.material_id = r.material_id JOIN public.ref_material_group g ON g.material_group = dm.material_group WHERE r.plant_id = 'HZL_DEMO_01' AND dm.material_type IN ('ZSPR','ZSPN') ORDER BY r.recommendation_id
```

## `plan_vs_actual.json`

Plan versus actual PO and GR spend in INR.

- Grain: month x group x type x shutdown-driven flag
- Context Flow sync `d21cdb89-5196-4a3f-a03d-2042d312b162`, asset `6b0d85620cfd49bd705dd39c`
- Checks:
  - Months 2024-01 to 2025-12. `varianceInr = planValueInr - actualPoValueInr` (verified on every row, max deviation 0.000000); `variancePct` is null where the plan is 0 (75 rows).
  - Values are INR only; rows are per group and type, the unit column (`uom`) is the group's base unit.

SQL:

```sql
SELECT b.calendar_month AS month, b.plant_id, b.material_group, b.material_type, g.base_uom AS uom, b.shutdown_driven, b.plan_value_inr, b.actual_po_value_inr, b.actual_gr_value_inr, b.variance_inr, CASE WHEN b.plan_value_inr = 0 THEN NULL ELSE ROUND(b.variance_inr / b.plan_value_inr * 100, 2) END AS variance_pct FROM public.business_plan_vs_actual b JOIN public.ref_material_group g ON g.material_group = b.material_group WHERE b.plant_id = 'HZL_DEMO_01' AND b.material_type IN ('ZSPR','ZSPN') ORDER BY b.calendar_month, b.material_group, b.material_type, b.shutdown_driven
```

## `shutdowns.json`

Planned shutdown calendar (history and planned events) for the plant.

- Grain: one shutdown event
- Context Flow sync `aa36ec84-5db3-4465-833f-17cf03c84395`, asset `6b1141d4ea482f3b9ef01e56`
- Checks:
  - 10 events, 122 shutdown days; two are PLANNED for the next 365 days (SD0049 2026-03-20 to 2026-04-03, SD0050 2026-09-16 to 2026-09-23). `days` equals end - start + 1 on every row.

SQL:

```sql
SELECT shutdown_id, plant_id, to_char(planned_start_date, 'YYYY-MM-DD') AS start_date, to_char(planned_end_date, 'YYYY-MM-DD') AS end_date, (planned_end_date - planned_start_date + 1) AS days, status FROM public.dim_shutdown_event WHERE plant_id = 'HZL_DEMO_01' ORDER BY planned_start_date
```

## `consumption_daily.json`

Daily net consumption quantity per material, with its unit.

- Grain: material x plant x day (dense spine)
- Context Flow sync `2ec85a89-4681-4b54-9ca0-b8f0a0a0c86e`, asset `6b0e9b3ed70feace5a98be72`
- Checks:
  - Dense spine: 50 materials x 1,461 days (2022-01-01 to 2025-12-31) = 73,050 rows, no duplicate material-day, days without movements are 0.
  - Net consumption = issues 261 minus reversals 262. The file has `uom: null` at the top because the materials use three units; each row carries its own `uom`. Never add quantities across units: EA 21,729,652; L 946,676; SET 948,007 over the whole history.
  - Independent reconciliation (separate query over the three movement partitions, same filters): total 23,624,335 net, first day 15,327, last day 18,962, 50 materials, 1,461 days. All equal the file.

SQL:

```sql
WITH mv AS (SELECT m.material_id, m.posting_date, m.movement_type, m.quantity FROM (SELECT material_id, posting_date, movement_type, quantity FROM public.fact_material_movement_part_001 WHERE plant_id = 'HZL_DEMO_01' AND movement_type IN (261, 262) UNION ALL SELECT material_id, posting_date, movement_type, quantity FROM public.fact_material_movement_part_002 WHERE plant_id = 'HZL_DEMO_01' AND movement_type IN (261, 262) UNION ALL SELECT material_id, posting_date, movement_type, quantity FROM public.fact_material_movement_part_003 WHERE plant_id = 'HZL_DEMO_01' AND movement_type IN (261, 262)) m JOIN public.dim_material dm ON dm.material_id = m.material_id WHERE dm.material_type IN ('ZSPR','ZSPN')), mats AS (SELECT dm.material_id, dm.material_group, dm.material_type, g.base_uom FROM public.dim_material dm JOIN public.ref_material_group g ON g.material_group = dm.material_group WHERE dm.material_type IN ('ZSPR','ZSPN') AND dm.material_id IN (SELECT DISTINCT material_id FROM mv)), days AS (SELECT generate_series((SELECT min(posting_date) FROM mv), (SELECT max(posting_date) FROM mv), INTERVAL '1 day')::date AS d), daily AS (SELECT material_id, posting_date, SUM(CASE WHEN movement_type = 261 THEN quantity ELSE -quantity END) AS q FROM mv GROUP BY 1, 2) SELECT to_char(days.d, 'YYYY-MM-DD') AS date, 'HZL_DEMO_01' AS plant_id, mats.material_id, mats.material_group, mats.material_type, mats.base_uom AS uom, COALESCE(daily.q, 0) AS net_consumption FROM mats CROSS JOIN days LEFT JOIN daily ON daily.material_id = mats.material_id AND daily.posting_date = days.d ORDER BY mats.material_id, days.d
```

## Data limits

- Slow-moving, non-moving and obsolete stock are 0 in every month and in the current stock: all 50 materials have `movement_class = ACTIVE` and the KPIs are 0 from 2022-12 to 2025-12. The data cannot show any slow, non-moving or obsolete stock for Plant 1; the dashboard should say so rather than hide the KPIs.
- `variance_pct` is null where the plan value is 0 (75 rows).
- Inventory status, ABC/XYZ and cover are a single snapshot (as of the date above), not a time series; the monthly trend comes from kpis.json.
- Planned shutdown days inside the forecast period come from `dim_shutdown_event` (SD0049, SD0050); the forecast itself is delivered by the forecast ticket.

## Reproduce

`python3 scripts/build_data.py` then `python3 scripts/build_docs.py` rebuild every file from the Context Flow CSV results; `scripts/sources.json` lists the sync, asset and SQL of each.

# Dashboard data contract (schemaVersion 4)

Every file in `public/data/` is written by script from Context Flow query results (Neon `neondb`, schema `public`). The dashboard reads only these files.

## DATA CONTRACT (schemaVersion 4)

- manifest.json: {schemaVersion: 4, generatedAt: ISO timestamp of this run, asOf: YYYY-MM-DD (the latest date the source data describes: inventory_classification.as_of_date, else the last day of the last month in kpis.json; never the run date), disclaimer: string (the disclaimer text from inventory_kpi_monthly), backcastIncluded: boolean, files: [{name, rows, generatedAt, source: {integrationId, syncId, assetId, sql}}], forecast: null or {experimentId, experimentCreatedAt, problemType, granularity: "day", predictionLength, seriesCount, preset, knownCovariateColumns: [string], futureAssetId, bestModel, metric: {name, value}, backtestError: {mae, wape, totalsWape: {"90": number, "180": number, "365": number}}, verdict, verdictReasons: [string], forecastAssetId, forecastFrom: YYYY-MM-DD, forecastTo: YYYY-MM-DD}}.
- dims.json: {plants: [{plantId, name, type, region}] (real plants only, never ALL_PLANTS), materialGroups: [{code, name}], materialTypes: [{code, name}] (the material types in scope, e.g. ZSPR and ZSPN; name from the data dictionary or a reference table, else the code), criticality: [{code, name}], movementClasses: [string], inventoryStatuses: [string]}. Sources: dim_plant, ref_material_group, ref_criticality, the distinct dim_material.material_type values in scope and the distinct values in inventory_classification.
- kpis.json: {catalog: [{code, label, uom, direction: "higher_is_better" | "lower_is_better" | "neutral", definition}], rows: [{month, plantId, kpiCode, value, scenario}]}. Source: inventory_kpi_monthly (posting_month, plant_id, kpi_code, kpi_value, kpi_uom, scenario_label), every KPI code and month. Here ALL_PLANTS IS kept: it is the portfolio value published by the source, and the dashboard shows it for the all-plants view instead of summing plants (ratios, percentages and days cannot be summed). catalog has one entry per kpi_code; label is a readable title; definition is one plain sentence; direction is lower_is_better for values, counts and days of excess, non-moving, slow-moving, obsolete, backorder, stockout, understock, delayed and days on hand, higher_is_better for turnover, critical spare availability, potential or target reduction and working-capital opportunity, neutral for volumes such as PO, PR and consumption counts and values.
- inventory_summary.json: {asOf, rows: [{plantId, materialGroup, materialType, criticality, movementClass, inventoryStatus, abcClass, materials, availableQty, valueInr}]}. Source: inventory_classification joined to dim_material, grouped by those dimensions; materials is a count, the others are sums. Real plants only.
- materials.json: {asOf, rows: [{materialId, plantId, description, materialGroup, materialType, criticality, abcClass, xyzClass, movementClass, inventoryStatus, availableQty, valueInr, daysOnHand, daysSinceLastConsumption, safetyStockQty, reorderPointQty, maxStockQty, trailing12mDemandQty}]}. Source: inventory_classification (one row per material x plant; sum storage locations) joined to dim_material for description, group and type. Real plants only.
- reorder.json: {asOf, rows: [{recommendationId, materialId, plantId, materialGroup, materialType, criticality, priority, recommendedPrDate, recommendedQty, estimatedValueInr, availableQty, openPrQty, openPoQty, safetyStockQty, reorderPointQty, reason, shutdownId}]}. Source: reorder_recommendation joined to dim_material for group, type and criticality. Real plants only.
- plan_vs_actual.json: {rows: [{month, plantId, materialGroup, materialType, shutdownDriven, planValueInr, actualPoValueInr, actualGrValueInr, varianceInr, variancePct}]}. Source: business_plan_vs_actual (calendar_month as month). Real plants only.
- consumption_daily.json: {from: YYYY-MM-DD, to: YYYY-MM-DD, uom: string or null, rows: [{date, plantId, materialId, netConsumption}]}. Daily net consumption (issues 261 minus reversals 262) per material and plant for every day of the history, days without movements 0 (dense spine, same checks as 6a). Source: the movement partitions. Real plants only. Compact JSON; if it would exceed 15 MB, publish rows per plant and day instead (materialId null), state that in SCHEMA.md and the report.
- forecast_holdout.json: {kind: "backtest", granularity: "day", note: "Predictions for held-out days the model did not see; not a forecast of future days.", experimentId, predictionLength, holdoutFrom: YYYY-MM-DD, holdoutTo: YYYY-MM-DD, metric: {name, value}, error: {mae, wape, totals: [{days: 90 | 180 | 365, wape}], shutdownDays: {actualAvg, predictedAvg}}, leaderboard: [{model, metric}], byPlantDay: [{plantId, date, actual, predicted}], byPlantMonth: [{plantId, month, actual, predicted}], series: [{seriesId, materialId, plantId, materialGroup, materialType, date, actual, predicted, lower, upper}]}. lower/upper are null when the file has no intervals. If series would exceed 15 MB, keep the series with the largest actual volume that fit, state that in note, and keep byPlantDay and byPlantMonth complete.
- forecast.json: {available: boolean, reason: string or null, kind: "forecast", granularity: "day", experimentId, assetId, predictionLength, forecastFrom: YYYY-MM-DD, forecastTo: YYYY-MM-DD, horizons: [{label: "3 months", days: 90}, {label: "6 months", days: 180}, {label: "12 months", days: 365}] (only those up to predictionLength), note: string, plannedShutdownDays: [{plantId, date, shutdownId}], totals: [{seriesId, materialId, plantId, materialGroup, materialType, days, predicted}], byPlantDay: [{plantId, date, dayAhead, predicted}], byPlantMonth: [{plantId, month, predicted, days}], rows: [{seriesId, materialId, plantId, materialGroup, materialType, date, dayAhead, predicted, lower, upper}]}. dayAhead is the day's step after the last history day (1 for the first forecast day, up to predictionLength). totals has one row per series and horizon: the sum of predicted over dayAhead 1 to days. byPlantDay sums predicted over every series of a plant and day; byPlantMonth sums it over calendar months (days = forecast days in that month, so a partial month is visible). predicted is the mean; lower and upper are the 0.1 and 0.9 quantiles of that day. totals, byPlantDay and byPlantMonth have no interval, because quantiles cannot be summed. plannedShutdownDays lists every day from dim_shutdown_event inside the forecast period for the plants in scope; the note says which covariates the model was given for the forecast days (knownCovariateColumns, from the future values file) or, if it had none, that it was not given the planned shutdown days. Values are not clipped: a negative value means more reversals than issues are expected. If rows would exceed 15 MB, keep the series with the largest total predicted that fit, state that in note, and keep totals, byPlantDay and byPlantMonth complete. With no forecast: {available: false, reason: "<why>", kind: "forecast", granularity: "day", horizons: [], plannedShutdownDays: [], totals: [], byPlantDay: [], byPlantMonth: [], rows: []}.
