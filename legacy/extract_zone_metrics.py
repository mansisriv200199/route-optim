#!/usr/bin/env python3
"""
Extract zone-by-zone metrics for the final report
"""

import json
import csv
from collections import defaultdict

# Zone configuration
ZONE_WARDS = {
    1: [1, 2, 3, 4],
    2: [5, 6, 8, 9, 19],
    3: [10, 11, 12, 13, 14],
    4: [7, 15, 16, 17, 18],
    5: [20, 21, 22, 23, 24],
    6: [25, 26, 27, 28, 46],
    7: [30, 31, 32, 33, 34],
    8: [40, 41, 42, 43, 64, 65],
    9: [35, 36, 37, 38, 39],
    10: [29, 44, 45, 47, 48],
    11: [49, 50, 51, 52, 53],
    12: [54, 55, 56, 57, 58],
    13: [59, 60, 61, 62, 63],
    14: [66, 67, 68, 69, 70]
}

def main():
    print("📊 Extracting Zone-by-Zone Metrics...")
    
    zone_data = []
    
    for zone_id in range(1, 15):
        json_file = f'zone_{zone_id}_targeted_merge.json'
        
        try:
            with open(json_file, 'r') as f:
                data = json.load(f)
            
            independent_count = len(data.get('independent_routes', []))
            merged_count = len(data.get('merged_results', []))
            optimized_total = independent_count + merged_count
            
            # Read baseline count from CSV (all_zones_detailed_report.csv)
            # For now, we'll calculate baseline from the zone
            
            zone_data.append({
                'zone': zone_id,
                'optimized_vehicles': optimized_total,
                'independent': independent_count,
                'merged': merged_count
            })
            
            print(f"   Zone {zone_id}: {optimized_total} vehicles ({independent_count} independent + {merged_count} merged)")
            
        except FileNotFoundError:
            print(f"   ⚠️  Zone {zone_id}: JSON file not found")
            continue
    
    # Read the detailed CSV to get baseline counts
    print("\n📂 Reading baseline data from CSV...")
    
    zone_baselines = defaultdict(set)
    
    with open('all_zones_detailed_report.csv', 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            zone = int(row['Zone'])
            orig_route = row['Original_Route']
            
            # Skip aggregate rows
            if 'AGGREGATE' not in orig_route and 'GROUP' not in orig_route:
                zone_baselines[zone].add(orig_route)
    
    # Combine data
    print("\n📋 Final Zone Summary:")
    print("-" * 80)
    print(f"{'Zone':<6} {'Baseline':<12} {'Optimized':<12} {'Saved':<10} {'% Saved':<10}")
    print("-" * 80)
    
    total_baseline = 0
    total_optimized = 0
    
    for zd in zone_data:
        zone_id = zd['zone']
        baseline = len(zone_baselines[zone_id])
        optimized = zd['optimized_vehicles']
        saved = baseline - optimized
        pct = (saved / baseline * 100) if baseline > 0 else 0
        
        total_baseline += baseline
        total_optimized += optimized
        
        print(f"{zone_id:<6} {baseline:<12} {optimized:<12} {saved:<10} {pct:<10.1f}%")
    
    print("-" * 80)
    total_saved = total_baseline - total_optimized
    total_pct = (total_saved / total_baseline * 100) if total_baseline > 0 else 0
    print(f"{'TOTAL':<6} {total_baseline:<12} {total_optimized:<12} {total_saved:<10} {total_pct:<10.1f}%")
    print("-" * 80)
    
    # Save to JSON for report generation
    final_data = []
    for zd in zone_data:
        zone_id = zd['zone']
        baseline = len(zone_baselines[zone_id])
        optimized = zd['optimized_vehicles']
        saved = baseline - optimized
        pct = (saved / baseline * 100) if baseline > 0 else 0
        
        final_data.append({
            'zone': zone_id,
            'wards': ', '.join(map(str, ZONE_WARDS[zone_id])),
            'baseline_vehicles': baseline,
            'optimized_vehicles': optimized,
            'vehicles_saved': saved,
            'reduction_pct': round(pct, 1)
        })
    
    with open('zone_metrics_summary.json', 'w') as f:
        json.dump(final_data, f, indent=2)
    
    print("\n✅ Saved zone_metrics_summary.json")

if __name__ == "__main__":
    main()
