#!/usr/bin/env python3
"""
Calculate accurate baseline vs optimized metrics for Zone 1
and generate complete comparison KML
"""

import json
import math
import xml.etree.ElementTree as ET

def get_route_metrics(coords):
    """Calculate distance (km)"""
    distance = 0
    if not coords:
        return 0
        
    for i in range(len(coords)-1):
        lat1, lon1 = coords[i]
        lat2, lon2 = coords[i+1]
        R = 6371
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        distance += R * c
        
    return distance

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

def process_zone1_data():
    # 1. Parse Original KML for Zone 1 Baseline
    print("📂 Parsing original KML...")
    tree = ET.parse('bmc-routes-all-14092022.kml')
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    zone1_routes = [] # List of dicts
    baseline_dist = 0
    
    for placemark in tree.findall('.//kml:Placemark', ns):
        schema = placemark.find('.//kml:SchemaData', ns)
        if not schema: continue
        meta = {d.get('name'): d.text for d in schema.findall('kml:SimpleData', ns)}
        
        try:
            ward = int(meta.get('ward', '').replace('Ward_', '').replace('Ward', '').strip())
            if ward in [1, 2, 3, 4, 5]:
                coords_text = placemark.find('.//kml:coordinates', ns).text.strip()
                coords = []
                for pt in coords_text.split():
                    parts = pt.split(',')
                    coords.append((float(parts[1]), float(parts[0]))) # lat, lon
                
                dist = get_route_metrics(coords)
                baseline_dist += dist
                
                zone1_routes.append({
                    'name': meta.get('route_name'),
                    'coords': coords,
                    'coords_str': coords_text,
                    'dist': dist
                })
        except:
            continue
            
    # 2. Parse Optimized JSON
    print("📂 Parsing optimization results...")
    with open('zone1_targeted_merge.json', 'r') as f:
        opt_data = json.load(f)
        
    independent_names = set(opt_data['independent_routes'])
    merged_results = opt_data['merged_results']
    
    # 3. Calculate Optimized Metrics
    optimized_dist = 0
    optimized_vehicles = [] # For KML
    
    # Independent routes distance (same as baseline)
    for r in zone1_routes:
        if r['name'] in independent_names:
            optimized_dist += r['dist']
            optimized_vehicles.append({
                'name': r['name'],
                'coords': r['coords'],
                'type': 'Independent (Kept)'
            })
            
    # Merged routes distance
    for res in merged_results:
        if 'routes' in res:
            for r in res['routes']:
                dist_m = float(r.get('metrics', {}).get('travelDistanceMeters', 0))
                optimized_dist += dist_m / 1000.0
                
                # Get coords for KML
                if 'routePolyline' in r:
                    decoded = decode_polyline(r['routePolyline']['points'])
                    optimized_vehicles.append({
                        'name': r.get('vehicleLabel', 'Merged Route'),
                        'coords': decoded,
                        'type': 'Merged (Optimized)'
                    })

    # 4. Print Summary
    print("\n" + "="*50)
    print("ZONE 1 FINAL COMPARISON")
    print("="*50)
    print(f"BASELINE:")
    print(f"  Vehicles: {len(zone1_routes)}")
    print(f"  Distance: {baseline_dist:.2f} km")
    
    print(f"\nOPTIMIZED:")
    print(f"  Vehicles: {len(optimized_vehicles)} (11 independent + {len(optimized_vehicles)-11} merged)")
    print(f"  Distance: {optimized_dist:.2f} km")
    
    veh_saved = len(zone1_routes) - len(optimized_vehicles)
    dist_diff = optimized_dist - baseline_dist
    
    print(f"\nNET CHANGE:")
    print(f"  Vehicles: -{veh_saved} ({-(veh_saved/len(zone1_routes)*100):.1f}%)")
    print(f"  Distance: {dist_diff:+.2f} km ({+(dist_diff/baseline_dist*100):.1f}%)")

    # 5. Generate Comprehensive KML
    kml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <name>Zone 1: Final Baseline vs Optimized</name>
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
    
    <Folder>
        <name>Original Baseline Routes (Red)</name>
'''
    # Add ALL original routes
    for r in zone1_routes:
        coords_str = ' '.join([f"{lon},{lat},0" for lat, lon in r['coords']])
        kml_content += f'''
        <Placemark>
            <name>{r['name']}</name>
            <styleUrl>#baseline</styleUrl>
            <LineString><coordinates>{coords_str}</coordinates></LineString>
        </Placemark>'''
        
    kml_content += '''
    </Folder>
    <Folder>
        <name>Final Optimized Solution (Green)</name>
'''
    
    # Add ALL optimized routes (Independent + Merged)
    for r in optimized_vehicles:
        coords_str = ' '.join([f"{lon},{lat},0" for lat, lon in r['coords']])
        kml_content += f'''
        <Placemark>
            <name>{r['name']}</name>
            <description>{r['type']}</description>
            <styleUrl>#optimized</styleUrl>
            <LineString><coordinates>{coords_str}</coordinates></LineString>
        </Placemark>'''
        
    kml_content += '''
    </Folder>
</Document>
</kml>'''

    with open('zone1_final_complete_comparison.kml', 'w') as f:
        f.write(kml_content)
    print("\n✅ KML generated: zone1_final_complete_comparison.kml")

if __name__ == "__main__":
    process_zone1_data()
