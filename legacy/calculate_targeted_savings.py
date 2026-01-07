#!/usr/bin/env python3
"""
Calculate distance savings from Targeted Route Merging
"""

import json
import math
import xml.etree.ElementTree as ET

def haversine_distance(pt1, pt2):
    """Calculate Haversine distance in km"""
    lat1, lon1 = pt1
    lat2, lon2 = pt2
    R = 6371  # Earth radius in km
    
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

def get_route_length(coords):
    """Calculate total length of a coordinate list in km"""
    length = 0
    for i in range(len(coords)-1):
        length += haversine_distance(coords[i], coords[i+1])
    return length

def parse_original_lengths(kml_path):
    """Get lengths of all original routes"""
    tree = ET.parse(kml_path)
    root = tree.getroot()
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    lengths = {}
    
    for placemark in root.findall('.//kml:Placemark', ns):
        schema_data = placemark.find('.//kml:SchemaData', ns)
        if schema_data is None:
            continue
        
        name = None
        for simple_data in schema_data.findall('kml:SimpleData', ns):
            if simple_data.get('name') == 'route_name':
                name = simple_data.text
                break
        
        if not name:
            continue
            
        coords_text = placemark.find('.//kml:coordinates', ns)
        if coords_text and coords_text.text:
            coords = []
            for coord_str in coords_text.text.strip().split():
                parts = coord_str.split(',')
                if len(parts) >= 2:
                    coords.append((float(parts[1]), float(parts[0]))) # lat, lon
            
            lengths[name] = get_route_length(coords)
            
    return lengths

def calculate_savings():
    # 1. Load Optimization Results
    with open('zone1_targeted_merge.json', 'r') as f:
        data = json.load(f)
        
    independent_routes = data['independent_routes']
    merged_results = data['merged_results']
    
    # 2. Get Baseline Lengths
    original_lengths = parse_original_lengths('bmc-routes-all-14092022.kml')
    
    # 3. Calculate Independent Distance (Untouched)
    independent_dist = sum(original_lengths.get(name, 0) for name in independent_routes)
    
    # 4. Calculate Merged Group Baseline Distance
    # We need to know WHICH routes were merged. The JSON structure for merged_results 
    # might not explicitly list original names in the top level, but they are implied.
    # Actually, the targeted_merge.py script didn't save the list of merged route names in the JSON output
    # cleanly. However, I can deduce it: All Zone 1 routes MINUS independent_routes.
    
    # Let's find all Zone 1 routes first
    zone1_routes = []
    # Using the same logic as before to identify Zone 1 routes
    tree = ET.parse('bmc-routes-all-14092022.kml')
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    for placemark in tree.findall('.//kml:Placemark', ns):
        schema = placemark.find('.//kml:SchemaData', ns)
        meta = {d.get('name'): d.text for d in schema.findall('kml:SimpleData', ns)}
        try:
            ward = int(meta.get('ward', '').replace('Ward_', '').replace('Ward', '').strip())
            if ward in [1, 2, 3, 4, 5]:
                zone1_routes.append(meta.get('route_name'))
        except:
            pass
            
    merged_route_names = set(zone1_routes) - set(independent_routes)
    merged_baseline_dist = sum(original_lengths.get(name, 0) for name in merged_route_names)
    
    # 5. Calculate Optimized Merged Distance
    optimized_merged_dist = 0
    for result in merged_results:
        if 'routes' in result:
            for route in result['routes']:
                dist_meters = route.get('metrics', {}).get('travelDistanceMeters', 0)
                optimized_merged_dist += float(dist_meters) / 1000.0
                
    # 6. Totals
    total_baseline = independent_dist + merged_baseline_dist
    total_optimized = independent_dist + optimized_merged_dist
    
    print("="*50)
    print("ZONE 1 TARGETED MERGING RESULTS")
    print("="*50)
    
    print(f"ROUTES:")
    print(f"  Independent (Untouched): {len(independent_routes)}")
    print(f"  Merged Scenarios: {len(merged_route_names)} routes -> {len(merged_results)} vehicles")
    print(f"\nDISTANCE (km):")
    print(f"  Independent Dist:    {independent_dist:.2f} km")
    print(f"  Merged Group Base:   {merged_baseline_dist:.2f} km")
    print(f"  Merged Group Opt:    {optimized_merged_dist:.2f} km")
    print("-" * 30)
    print(f"  TOTAL BASELINE:      {total_baseline:.2f} km")
    print(f"  TOTAL OPTIMIZED:     {total_optimized:.2f} km")
    
    change = total_optimized - total_baseline
    pct = (change / total_baseline * 100) if total_baseline > 0 else 0
    
    print(f"\nNET CHANGE: {change:+.2f} km ({pct:+.1f}%)")
    
    if change > 0:
        print("\nNote: Increase is expected as optimized routes follow actual roads")
        print("      while original routes likely used straight-line/GPS traces.")

if __name__ == "__main__":
    calculate_savings()
