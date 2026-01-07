#!/usr/bin/env python3
"""
Generate detailed comparison table for Zone 1
Route-by-Route: Baseline vs Optimized (Distance & Time)
"""

import json
import math
import csv
import xml.etree.ElementTree as ET

def haversine_distance(coords):
    """Calculate total km for a list of coordinates"""
    dist = 0
    if not coords: return 0
    for i in range(len(coords)-1):
        lat1, lon1 = coords[i]
        lat2, lon2 = coords[i+1]
        R = 6371
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        dist += R * c
    return dist

def get_baseline_data():
    """Get baseline metrics for all 28 Zone 1 routes"""
    tree = ET.parse('bmc-routes-all-14092022.kml')
    root = tree.getroot()
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    baseline = {}
    
    for placemark in root.findall('.//kml:Placemark', ns):
        schema = placemark.find('.//kml:SchemaData', ns)
        if not schema: continue
        meta = {d.get('name'): d.text for d in schema.findall('kml:SimpleData', ns)}
        
        try:
            ward = int(meta.get('ward', '').replace('Ward_', '').replace('Ward', '').strip())
            if ward in [1, 2, 3, 4, 5]:
                name = meta.get('route_name')
                coords_text = placemark.find('.//kml:coordinates', ns).text.strip()
                coords = []
                for pt in coords_text.split():
                    parts = pt.split(',')
                    coords.append((float(parts[1]), float(parts[0])))
                
                dist_km = haversine_distance(coords)
                # Est. time: 15 km/h avg speed for garbage trucks + stop time
                # Simple approximation for baseline since we don't have actuals
                time_min = (dist_km / 15.0) * 60 + (len(coords) * 0.5) # 30s per stop approx
                
                baseline[name] = {
                    'dist_km': dist_km,
                    'time_min': time_min,
                    'status': 'Pending'
                }
        except:
            continue
            
    return baseline

def generate_report():
    baseline = get_baseline_data()
    
    with open('zone1_targeted_merge.json', 'r') as f:
        data = json.load(f)
        
    independent_routes = set(data['independent_routes'])
    merged_results = data['merged_results']
    
    rows = []
    
    # 1. Process Independent Routes (Unchanged)
    for name in independent_routes:
        if name in baseline:
            base = baseline[name]
            rows.append({
                'Original_Route': name,
                'Optimized_Vehicle': name, # Same vehicle
                'Type': 'Independent (Kept)',
                'Baseline_Dist_km': f"{base['dist_km']:.2f}",
                'Baseline_Time_min': f"{base['time_min']:.0f}",
                'Optimized_Dist_km': f"{base['dist_km']:.2f}", # No change
                'Optimized_Time_min': f"{base['time_min']:.0f}", # No change
                'Change_Dist_km': "0.00",
                'Change_Time_min': "0"
            })
            baseline[name]['status'] = 'Processed'
            
    # 2. Process Merged Routes with explicit mapping
    # We need to know which routes belong to which group.
    # The JSON result for merged_results contains 'routes' list, which corresponds to VEHICLES.
    # The 'targeted_merge.py' logic grouped routes sequentially.
    # To map accurately, we need to know the grouping. 
    # Since we can't easily reverse-engineer it from just the result JSON,
    # let's assume the order of processing (Group 0, Group 1..) aligns with the result list.
    
    # Re-run the grouping logic to get the exact mapping
    from targeted_merge import find_merge_groups, parse_kml_routes
    from optimize_zone1_individual import parse_zone1_routes
    
    print("🔄 Re-analyzing groups to map routes...")
    zone1_routes_objs = parse_zone1_routes('bmc-routes-all-14092022.kml')
    merge_groups, _ = find_merge_groups(zone1_routes_objs)
    
    # Create mapping: Route Name -> Group ID
    route_to_group = {}
    for g_idx, group in enumerate(merge_groups):
        for r in group:
            route_to_group[r.route_name] = g_idx
            
    # Define remaining (merged) routes
    remaining_routes = [k for k, v in baseline.items() if v['status'] == 'Pending']

    # Process original routes that were merged
    for name in remaining_routes:
        base = baseline[name]
        group_id = route_to_group.get(name)
        
        target_vehicle = "Unknown"
        opt_dist_share = "-"
        opt_time_share = "-"
        
        if group_id is not None and group_id < len(merged_results):
            result = merged_results[group_id]
            target_vehicle = f"Merged Vehicle {group_id+1}"
            
            # Get TOTAL metrics for this merged vehicle
            total_dist = 0
            total_time = 0
            if 'routes' in result:
                for r in result['routes']:
                    total_dist += float(r.get('metrics', {}).get('travelDistanceMeters', 0)) / 1000.0
                    total_time += float(r.get('metrics', {}).get('totalDuration', '0s').rstrip('s')) / 60.0
            
            # Apportion metrics? No, just show the vehicle total and note it's shared
            opt_dist_share = f"{total_dist:.2f} (Shared)"
            opt_time_share = f"{total_time:.0f} (Shared)"
            
        rows.append({
            'Original_Route': name,
            'Optimized_Vehicle': target_vehicle,
            'Type': 'Merged',
            'Baseline_Dist_km': f"{base['dist_km']:.2f}",
            'Baseline_Time_min': f"{base['time_min']:.0f}",
            'Optimized_Dist_km': opt_dist_share,
            'Optimized_Time_min': opt_time_share,
            'Change_Dist_km': "See Group",
            'Change_Time_min': "See Group"
        })

    # Add Summary Rows for Groups
    for g_idx, group in enumerate(merge_groups):
        base_dist_total = sum(baseline[r.route_name]['dist_km'] for r in group if r.route_name in baseline)
        
        result = merged_results[g_idx] if g_idx < len(merged_results) else None
        opt_dist_total = 0
        if result and 'routes' in result:
             for r in result['routes']:
                opt_dist_total += float(r.get('metrics', {}).get('travelDistanceMeters', 0)) / 1000.0
        
        rows.append({
            'Original_Route': f"GROUP {g_idx+1} TOTAL ({len(group)} routes)",
            'Optimized_Vehicle': f"Merged Vehicle {g_idx+1}",
            'Type': 'Group Summary',
            'Baseline_Dist_km': f"{base_dist_total:.2f}",
            'Baseline_Time_min': "-",
            'Optimized_Dist_km': f"{opt_dist_total:.2f}",
            'Optimized_Time_min': "-",
            'Change_Dist_km': f"{opt_dist_total - base_dist_total:.2f}",
            'Change_Time_min': "-"
        })

    # Write CSV
    csv_file = 'zone1_detailed_comparison.csv'
    headers = ['Original_Route', 'Optimized_Vehicle', 'Type', 
               'Baseline_Dist_km', 'Baseline_Time_min', 
               'Optimized_Dist_km', 'Optimized_Time_min', 
               'Change_Dist_km', 'Change_Time_min']
               
    with open(csv_file, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)
        
    print(f"✅ Generated detailed comparison with mapping: {csv_file}")
    
    # Print sample mapping
    print(f"\n{'-'*100}")
    print(f"{'ORIGINAL ROUTE':<30} | {'OPTIMIZED VEHICLE':<25} | {'TYPE':<10}")
    print(f"{'-'*100}")
    for row in rows:
        if row['Type'] == 'Merged':
            print(f"{row['Original_Route'][:30]:<30} | {row['Optimized_Vehicle']:<25} | {row['Type']}")
    print(f"{'-'*100}")

if __name__ == "__main__":
    generate_report()
