import csv

counts = {
    'Independent': 0,
    'Merged': 0,
    'Merged Result': 0,
    'Other': 0
}

with open('all_zones_detailed_report.csv', 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        t = row.get('Type', '')
        if t in counts:
            counts[t] += 1
        else:
            counts['Other'] += 1

print("Row Counts by Type:")
for k, v in counts.items():
    print(f"{k}: {v}")

baseline = counts['Independent'] + counts['Merged']
optimized = counts['Independent'] + counts['Merged Result']
saved = baseline - optimized

print(f"\nCalculated Metrics:")
print(f"Baseline Vehicles: {baseline}")
print(f"Optimized Vehicles: {optimized}")
print(f"Vehicles Saved: {saved}")
