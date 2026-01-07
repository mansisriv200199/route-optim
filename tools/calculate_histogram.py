import csv

buckets = {
    "< 30": 0,
    "30-60": 0,
    "60-90": 0,
    "90-120": 0,
    "120-150": 0,
    "150-180": 0,
    "> 180": 0
}

total_routes = 0
zones_included = [str(i) for i in range(4, 15)] # Zones 4-14

with open('all_zones_detailed_report.csv', 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        if row['Zone'] not in zones_included:
            continue
            
        try:
            duration = float(row['Baseline_Time_min'])
            total_routes += 1
            
            if duration < 30:
                buckets["< 30"] += 1
            elif 30 <= duration < 60:
                buckets["30-60"] += 1
            elif 60 <= duration < 90:
                buckets["60-90"] += 1
            elif 90 <= duration < 120:
                buckets["90-120"] += 1
            elif 120 <= duration < 150:
                buckets["120-150"] += 1
            elif 150 <= duration < 180:
                buckets["150-180"] += 1
            else:
                buckets["> 180"] += 1
        except ValueError:
            continue

print("Total Routes (Zones 4-14):", total_routes)
for k, v in buckets.items():
    print(f"{k}: {v}")
