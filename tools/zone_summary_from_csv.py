import csv
import collections

zone_stats = collections.defaultdict(lambda: {'baseline': 0, 'optimized': 0, 'saved': 0})

with open('all_zones_detailed_report.csv', 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        z = row['Zone']
        t = row['Type']
        
        if t == 'Independent':
            zone_stats[z]['baseline'] += 1
            zone_stats[z]['optimized'] += 1
        elif t == 'Merged':
            zone_stats[z]['baseline'] += 1
        elif t == 'Merged Result':
            zone_stats[z]['optimized'] += 1
            zone_stats[z]['saved'] = zone_stats[z]['baseline'] - zone_stats[z]['optimized']

print(f"{'Zone':<5} | {'Baseline':<8} | {'Optimized':<9} | {'Saved':<5} | {'Pct':<5}")
print("-" * 50)
total_b = 0
total_o = 0
total_s = 0

for z in sorted(zone_stats.keys(), key=int):
    # Only Zones 4-14 should be here, but filter just in case
    if z in ['1', '2', '3']: continue
    
    b = zone_stats[z]['baseline']
    o = zone_stats[z]['optimized']
    s = b - o
    pct = (s/b)*100 if b>0 else 0
    
    total_b += b
    total_o += o
    total_s += s
    
    print(f"{z:<5} | {b:<8} | {o:<9} | {s:<5} | {pct:.1f}%")

print("-" * 50)
tpct = (total_s/total_b)*100 if total_b>0 else 0
print(f"{'TOT':<5} | {total_b:<8} | {total_o:<9} | {total_s:<5} | {tpct:.1f}%")
