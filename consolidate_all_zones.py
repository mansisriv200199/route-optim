#!/usr/bin/env python3
"""
Consolidate results from all 14 zones:
1. Generate detailed CSV report (Baseline vs Optimized)
2. Generate comprehensive KML (Red = Original, Green = Optimized)
"""

import json
import math
import csv
import os
import xml.etree.ElementTree as ET
from targeted_merge import find_merge_groups, Route

# Zone Mapping (Same as targeted_merge.py)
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

WARD_TO_ZONE = {}
for z, wards in ZONE_WARDS.items():
    for w in wards:
        WARD_TO_ZONE[w] = z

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

def decode_polyline(encoded):
    """Decode Google polyline string"""
    coords = []
    index = 0
    lat = 0
    lng = 0
    while index < len(encoded):
        result = 0
        shift = 0
        while True:
            b = ord(encoded[index]) - 63
            index += 1
            result |= (b & 0x1f) << shift
            shift += 5
            if b < 0x20: break
        dlat = ~(result >> 1) if (result & 1) else (result >> 1)
        lat += dlat
        result = 0
        shift = 0
        while True:
            b = ord(encoded[index]) - 63
            index += 1
            result |= (b & 0x1f) << shift
            shift += 5
            if b < 0x20: break
        dlng = ~(result >> 1) if (result & 1) else (result >> 1)
        lng += dlng
        coords.append((lat / 1e5, lng / 1e5))
    return coords

def parse_all_baseline_routes():
    print("📂 Parsing baseline KML for all zones...")
    tree = ET.parse('bmc-routes-all-14092022.kml')
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    zone_routes = {i: [] for i in range(1, 15)}
    baseline_metrics = {}
    
    for placemark in tree.findall('.//kml:Placemark', ns):
        schema = placemark.find('.//kml:SchemaData', ns)
        if not schema: continue
        meta = {d.get('name'): d.text for d in schema.findall('kml:SimpleData', ns)}
        
        try:
            ward = int(meta.get('ward', '').replace('Ward_', '').replace('Ward', '').strip())
            zone_id = WARD_TO_ZONE.get(ward)
            
            if zone_id and zone_id in zone_routes:
                route_name = meta.get('route_name')
                coords_text = placemark.find('.//kml:coordinates', ns).text.strip()
                coords = []
                for pt in coords_text.split():
                    parts = pt.split(',')
                    coords.append((float(parts[1]), float(parts[0])))
                
                dist_km = haversine_distance(coords)
                # Approx time: 15km/h + 30s per stop
                time_min = (dist_km / 15.0) * 60 + (len(coords) * 0.5)
                
                route_obj = Route(route_name, str(zone_id), str(ward), coords)
                zone_routes[zone_id].append(route_obj)
                
                baseline_metrics[route_name] = {
                    'zone': zone_id,
                    'dist_km': dist_km,
                    'time_min': time_min,
                    'coords': coords
                }
        except:
            continue
            
    return zone_routes, baseline_metrics

def main():
    # 1. Load Baseline
    zone_routes_map, baseline_metrics = parse_all_baseline_routes()
    
    csv_rows = []
    
    # KML Structure
    kml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <name>Bhopal Waste Collection: Final Optimized Comparison</name>
    <open>1</open>
    <Style id="baseline">
        <LineStyle>
            <color>ff0000ff</color> <!-- RED -->
            <width>2</width>
        </LineStyle>
    </Style>
    <Style id="optimized">
        <LineStyle>
            <color>ff00ff00</color> <!-- GREEN -->
            <width>3</width>
        </LineStyle>
    </Style>
'''

    total_baseline_vehicles = 0
    total_opt_vehicles = 0
    
    # 2. Process Each Zone
    for z_id in range(1, 15):
        json_file = f'output/zone_data/zone_{z_id}_targeted_merge.json'
        if not os.path.exists(json_file):
            print(f"⚠️  Missing result file for Zone {z_id}")
            continue
            
        print(f"🌍 Processing Zone {z_id} results...")
        with open(json_file, 'r') as f:
            data = json.load(f)
            
        independent_routes = set(data['independent_routes'])
        merged_results = data['merged_results']
        
        # Determine grouping mapping by re-running logic
        # We need the Route objects for this zone
        z_routes = zone_routes_map[z_id]
        merge_groups, _ = find_merge_groups(z_routes)
        
        # Map Route Name -> Group ID
        route_to_group = {}
        for g_idx, group in enumerate(merge_groups):
            for r in group:
                route_to_group[r.route_name] = g_idx
                
        # --- Generate KML Folders for this Zone ---
        kml_content += f'''
    <Folder>
        <name>Zone {z_id} Routes</name>
        <Folder>
            <name>Original (Red)</name>
'''
        # Add All Original Routes for Zone to KML
        for r in z_routes:
            coords_str = ' '.join([f"{lon},{lat},0" for lat, lon in r.coordinates])
            kml_content += f'''
            <Placemark>
                <name>{r.route_name}</name>
                <styleUrl>#baseline</styleUrl>
                <LineString><coordinates>{coords_str}</coordinates></LineString>
            </Placemark>'''
            
        kml_content += '''
        </Folder>
        <Folder>
            <name>Optimized (Green)</name>
'''

        # Track processed for CSV
        processed_routes = set()
        
        # A. Independent Routes (Unchanged)
        for r_name in independent_routes:
            if r_name in baseline_metrics:
                base = baseline_metrics[r_name]
                # CSV
                csv_rows.append({
                    'Zone': z_id,
                    'Original_Route': r_name,
                    'Optimized_Vehicle': r_name,
                    'Type': 'Independent',
                    'Baseline_Dist_km': f"{base['dist_km']:.2f}",
                    'Baseline_Time_min': f"{base['time_min']:.0f}",
                    'Optimized_Dist_km': f"{base['dist_km']:.2f}",
                    'Optimized_Time_min': f"{base['time_min']:.0f}",
                })
                # KML
                coords_str = ' '.join([f"{lon},{lat},0" for lat, lon in base['coords']])
                kml_content += f'''
            <Placemark>
                <name>{r_name}</name>
                <description>Independent Route</description>
                <styleUrl>#optimized</styleUrl>
                <LineString><coordinates>{coords_str}</coordinates></LineString>
            </Placemark>'''
                
                processed_routes.add(r_name)
                total_opt_vehicles += 1

        # B. Merged Routes
        # 1. Add Source Routes to CSV (Mapped to Merged Vehicle)
        for r in z_routes:
            if r.route_name in processed_routes: continue
            
            group_id = route_to_group.get(r.route_name)
            target_veh = "Unknown"
            base = baseline_metrics.get(r.route_name, {'dist_km':0, 'time_min':0})
            
            if group_id is not None:
                target_veh = f"Zone {z_id} Merged Vehicle {group_id+1}"
                
            csv_rows.append({
                'Zone': z_id,
                'Original_Route': r.route_name,
                'Optimized_Vehicle': target_veh,
                'Type': 'Merged',
                'Baseline_Dist_km': f"{base['dist_km']:.2f}",
                'Baseline_Time_min': f"{base['time_min']:.0f}",
                'Optimized_Dist_km': "Shared",
                'Optimized_Time_min': "Shared",
            })
            
        # 2. Add Merged Vehicle Outcomes to CSV and KML
        for g_idx, res in enumerate(merged_results):
            opt_dist = 0
            opt_time = 0
            coords = []
            
            if 'routes' in res:
                for r in res['routes']:
                    opt_dist += float(r.get('metrics', {}).get('travelDistanceMeters', 0)) / 1000.0
                    total_dur = r.get('metrics', {}).get('totalDuration', '0s')
                    opt_time += float(total_dur.rstrip('s')) / 60.0
                    
                    if 'routePolyline' in r:
                        coords = decode_polyline(r['routePolyline']['points'])
            
            veh_name = f"Zone {z_id} Merged Vehicle {g_idx+1}"
            
            # CSV Summary Row
            csv_rows.append({
                'Zone': z_id,
                'Original_Route': f"GROUP {g_idx+1} AGGREGATE",
                'Optimized_Vehicle': veh_name,
                'Type': 'Merged Result',
                'Baseline_Dist_km': "-",
                'Baseline_Time_min': "-",
                'Optimized_Dist_km': f"{opt_dist:.2f}",
                'Optimized_Time_min': f"{opt_time:.0f}",
            })
            
            # KML
            if coords:
                coords_str = ' '.join([f"{lon},{lat},0" for lat, lon in coords])
                kml_content += f'''
            <Placemark>
                <name>{veh_name}</name>
                <description>Optimized Merged Route</description>
                <styleUrl>#optimized</styleUrl>
                <LineString><coordinates>{coords_str}</coordinates></LineString>
            </Placemark>'''
            
            total_opt_vehicles += 1

        kml_content += '''
        </Folder>
    </Folder>
'''
        total_baseline_vehicles += len(z_routes)

    kml_content += '''
</Document>
</kml>
'''

    # Write Files
    print(f"\n📊 Summary:")
    print(f"   Original Vehicles: {total_baseline_vehicles}")
    print(f"   Optimized Vehicles: {total_opt_vehicles}")
    print(f"   Total Saved: {total_baseline_vehicles - total_opt_vehicles}")

    print("\n💾 Saving output files...")
    
    with open('output/final/all_zones_comparison.kml', 'w') as f:
        f.write(kml_content)
    print("   ✅ Created all_zones_comparison.kml")
    
    csv_headers = ['Zone', 'Original_Route', 'Optimized_Vehicle', 'Type', 
                   'Baseline_Dist_km', 'Baseline_Time_min', 
                   'Optimized_Dist_km', 'Optimized_Time_min']
    with open('output/final/all_zones_detailed_report.csv', 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=csv_headers)
        writer.writeheader()
        writer.writerows(csv_rows)
    print("   ✅ Created all_zones_detailed_report.csv")

if __name__ == "__main__":
    main()
