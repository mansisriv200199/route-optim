#!/usr/bin/env python3
"""
Calculate aggregate distance and time impact from detailed report
"""

import csv

def calculate_impact():
    print("📊 Calculation Operational Impact...")
    
    total_baseline_dist = 0
    total_baseline_time = 0 # approx
    
    total_opt_dist = 0
    total_opt_time = 0
    
    with open('all_zones_detailed_report.csv', 'r') as f:
        reader = csv.DictReader(f)
        
        for row in reader:
            type_ = row['Type']
            
            # 1. BASELINE TOTALS
            # Sum up baseline for 'Independent' and 'Merged' source rows
            if type_ in ['Independent', 'Merged']:
                try:
                    d = float(row['Baseline_Dist_km'])
                    t = float(row['Baseline_Time_min'])
                    total_baseline_dist += d
                    total_baseline_time += t
                except ValueError:
                    pass
            
            # 2. OPTIMIZED TOTALS
            # Sum up optimized for 'Independent' and 'Merged Result' rows
            if type_ in ['Independent', 'Merged Result']:
                try:
                    d_opt = float(row['Optimized_Dist_km'])
                    t_opt = float(row['Optimized_Time_min'])
                    total_opt_dist += d_opt
                    total_opt_time += t_opt
                except ValueError:
                    pass

    # Print Results
    print("\n" + "="*50)
    print("🏙️  CITY-WIDE OPERATIONAL IMPACT (14 ZONES)")
    print("="*50)
    
    print(f"\n📏 DISTANCE (KM):")
    print(f"   Baseline:   {total_baseline_dist:,.2f} km")
    print(f"   Optimized:  {total_opt_dist:,.2f} km")
    diff_km = total_opt_dist - total_baseline_dist
    pct_km = (diff_km / total_baseline_dist) * 100
    print(f"   Change:     {diff_km:+.2f} km ({pct_km:+.1f}%)")
    
    print(f"\n⏱️  TIME (HOURS):")
    # Convert min to hours
    base_hr = total_baseline_time / 60
    opt_hr = total_opt_time / 60
    
    print(f"   Baseline:   {base_hr:,.1f} hrs")
    print(f"   Optimized:  {opt_hr:,.1f} hrs")
    diff_hr = opt_hr - base_hr
    pct_hr = (diff_hr / base_hr) * 100
    print(f"   Change:     {diff_hr:+.1f} hrs ({pct_hr:+.1f}%)")
    
    # Efficiency per Vehicle
    print(f"\n🚚 FLEET EFFICIENCY:")
    print(f"   Avg km per Vehicle (Base): {total_baseline_dist/407:.1f} km")
    print(f"   Avg km per Vehicle (Opt):  {total_opt_dist/209:.1f} km")

if __name__ == "__main__":
    calculate_impact()
