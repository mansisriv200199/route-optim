
import json
import os
import collections

def main():
    zones_dir = "."
    results = []
    
    total_baseline = 0
    total_optimized = 0
    total_saved = 0
    
    print(f"{'Zone':<5} | {'Baseline':<8} | {'Optimized':<9} | {'Saved':<5} | {'Reduction %':<11}")
    print("-" * 50)
    
    for filename in sorted(os.listdir(zones_dir)):
        if filename.startswith("zone_") and filename.endswith("_targeted_merge.json"):
            zone_id = filename.split("_")[1]
            
            # Skip Zones 1-3
            if zone_id in ['1', '2', '3']:
                continue
                
            with open(filename, 'r') as f:
                data = json.load(f)
                
            baseline = data['summary']['total_initial_routes']
            optimized = data['summary']['final_route_count']
            saved = baseline - optimized
            pct = (saved / baseline) * 100 if baseline > 0 else 0
            
            total_baseline += baseline
            total_optimized += optimized
            total_saved += saved
            
            print(f"{zone_id:<5} | {baseline:<8} | {optimized:<9} | {saved:<5} | {pct:.1f}%")
            
    print("-" * 50)
    total_pct = (total_saved / total_baseline) * 100 if total_baseline > 0 else 0
    print(f"{'TOTAL':<5} | {total_baseline:<8} | {total_optimized:<9} | {total_saved:<5} | {total_pct:.1f}%")

if __name__ == "__main__":
    main()
