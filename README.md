# Bhopal Waste Collection Route Optimization

This project contains the codebase, analysis scripts, and final reports for the route optimization project for Bhopal Municipal Corporation (Zones 4-14).

## Project Overview

The goal of this project was to optimize waste collection routes to reduce operational costs (fuel, labor, maintenance) while maintaining 100% service coverage. The analysis successfully identified opportunities to **reduce the fleet by 93 vehicles (27.9%)**, resulting in estimated annual savings of ₹2.0-2.6 crore.

## Directory Structure

*   **root**: Contains the main execution scripts and the final HTML report.
*   **output/final/**: Contains the generated deliverables:
    *   `all_zones_comparison.kml`: Visual comparison of Baseline vs. Optimized routes (view in Google Earth).
    *   `all_zones_detailed_report.csv`: Detailed metrics for every route.
*   **output/zone_data/**: Intermediate JSON and KML results for individual zones.
*   **tools/**: Helper scripts used for data verification, histogram calculation, and csv cleaning.
*   **legacy/**: Scripts from Phase 1 and previous experiments.

## Key Scripts

1.  **`targeted_merge.py`**:
    *   The core optimization engine.
    *   Reads the baseline KML (`bmc-routes-all-14092022.kml`).
    *   Identifies inefficient routes (<5km) and merges them based on proximity and road network distance.
    *   Generates `zone_X_targeted_merge.json` files in `output/zone_data/`.

2.  **`consolidate_all_zones.py`**:
    *   Reads the per-zone JSON results.
    *   Aggregates metrics city-wide.
    *   Generates the final `output/final/all_zones_detailed_report.csv` and `output/final/all_zones_comparison.kml`.

3.  **`report.html`**:
    *   The comprehensive executive report presenting findings, methodology, and financial impact.

## Usage

To re-run the analysis (requires `bmc-routes-all-14092022.kml` in root):

```bash
# 1. Run Optimization (Generates intermediate data)
python3 targeted_merge.py

# 2. Generate Final Deliverables
python3 consolidate_all_zones.py
```
