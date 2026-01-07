# Phase 2: Route Optimization Implementation Plan

Optimize Bhopal Municipal Corporation waste collection routes using Google Route Optimization API.

> [!NOTE]
> **Scope Update**:
> 1. **Optimization Level**: Zone-level (14 zones, excluding specific Old Bhopal wards).
> 2. **Objective**: Minimize **Total Distance** (primary) + **Vehicle Count** (secondary).

---

## 1. Baseline Metrics (Scope: New Bhopal Only)

This optimization phase targets the **438 routes** in the "New Bhopal" area.

| Metric | Baseline Value |
|--------|----------------|
| **Total Routes** | **438** |
| **Total Distance** | **2,868.5 km** |
| **Total Time** | **190.3 hours** |
| **Average Route Time** | **26.1 min** |
| **Max Route Time** | **140.7 min** |

---

## 2. Optimization Scope: Zone-Level

### Zone-to-Ward Mapping

| Zone | Included Wards | Excluded Wards (Old Bhopal) |
|------|----------------|------------------------------|
| **1** | 1, 2, 3, 4 | — |
| **2** | 5, 6, 8, 19 | 9 |
| **3** | 10, 11, 12, 13 | 14 |
| **4** | 15, 16, 18 | 7, 17 |
| **5** | 20, 21 | 22, 23, 24 |
| **6** | 25, 26, 27, 28, 46 | — |
| **7** | 30, 31, 32 | 33, 34 |
| **8** | 64, 65 | 40, 41, 42, 43 |
| **9** | 36, 37, 38, 39 | 35 |
| **10** | 44, 45, 47, 48 | 29 |
| **11** | 49, 50, 51, 52, 53 | — |
| **12** | 54, 55, 56, 57, 58 | — |
| **13** | 59, 60, 61, 62, 63 | — |
| **14** | 66, 67, 68, 69, 70 | — |

**Total**: 14 zones to optimize (6 fully included, 8 partially included).

---

## 3. Optimization Goals & Constraints

### Objective Function (Multi-Objective)

Minimize weighted combination of:
1. **Total Distance** (primary): `costPerKilometer = 1.0`
2. **Vehicle Count** (secondary): `fixedCost = X` per vehicle

The `fixedCost` parameter penalizes adding vehicles, encouraging route consolidation. Value to be tuned based on initial results (suggested starting value: equivalent to ~5-10 km of driving).

### Constraints
1. **Completion**: All **39,465 turning points** (collection spots) must be visited.
2. **Time Limit**: No single route can exceed **140.7 minutes**.
3. **Zone Boundaries**: Vehicles optimize within their assigned Zone (can visit multiple wards in the same zone).
4. **Depot**: Routes start/end at original GPS trace points (no central depot).

### Route Combining Strategy
- Within each zone, routes from different wards can be combined if:
  - Total time ≤ 140.7 minutes
  - Both wards are in the same zone
  - Reduces total distance or vehicle count

---

## 4. Cost Estimate

> **Rate**: $3.00 per 1,000 elements (shipments).

| Item | Count | Cost |
|------|-------|------|
| Collection Points | 39,465 | $118.40 |
| **Estimated Total** | — | **$118.40** |

---

## 5. Technical Implementation

### Script: `optimize_routes.py`

#### Key Functions
1. **`extract_turning_points()`**: Uses 45° threshold.
2. **`optimize_zone()`**:
   - **Input**: All turning points from included wards in the zone.
   - **Shipments**: Collection points.
   - **Vehicles**: Equal to current route count, with flexible assignment.
   - **Cost Model**:
     - `costPerKilometer = 1.0` (distance)
     - `fixedCost = 5.0` (vehicle usage penalty, ~equivalent to 5 km)
   - **Constraint**: `endTimeWindows` ≤ 140.7 min.
3. **`process_all_zones()`**: Iterate through 14 zones.

#### Data Flow
1. Parse KML → Extract Points, Wards, Zones.
2. Group routes by zone (exclude Old Bhopal wards).
3. For each Zone:
   - Build optimization request.
   - Call Google Route Optimization API.
   - Parse response (routes, distance, vehicle count).
4. Aggregate & compare vs baseline.

---

## 6. Output Artifacts

1. **`optimized_distance.csv`**:
   - `zone_id`, `wards_included`, `original_routes`, `optimized_routes`, `baseline_km`, `optimized_km`, `savings_km`, `vehicles_saved`.
2. **`report.html` (Updated)**:
   - Zone-wise comparison.
   - Fleet reduction metrics.
   - Distance savings dashboard.

---

## 7. Execution Steps

1. ✅ Route Optimization API enabled
2. Parse data & map routes to zones
3. Test with ONE zone
4. Run all 14 zones
5. Generate comparison report
