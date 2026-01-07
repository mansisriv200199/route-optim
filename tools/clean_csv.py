import csv
import os

input_file = 'all_zones_detailed_report.csv'
output_file = 'all_zones_detailed_report_cleaned.csv'
excluded_zones = {'1', '2', '3'}

with open(input_file, 'r') as f_in, open(output_file, 'w', newline='') as f_out:
    reader = csv.DictReader(f_in)
    writer = csv.DictWriter(f_out, fieldnames=reader.fieldnames)
    
    writer.writeheader()
    
    count = 0
    removed = 0
    for row in reader:
        if row['Zone'] in excluded_zones:
            removed += 1
            continue
        writer.writerow(row)
        count += 1

print(f"Processed {count + removed} rows.")
print(f"Removed {removed} rows (Zones 1-3).")
print(f"Kept {count} rows.")

# Overwrite original
os.replace(output_file, input_file)
