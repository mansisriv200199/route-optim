#!/usr/bin/env python3
"""
Generate comparison KML for Zone 1 Consolidation Test
Original Routes (Red) vs Time-Optimized Routes (Green)
"""

import json
import xml.etree.ElementTree as ET

def decode_polyline(encoded):
    """Decode Google polyline string to lat/lon coordinates"""
    coords = []
    index = 0
    lat = 0
    lng = 0
    
    while index < len(encoded):
        # Decode latitude
        result = 0
        shift = 0
        while True:
            b = ord(encoded[index]) - 63
            index += 1
            result |= (b & 0x1f) << shift
            shift += 5
            if b < 0x20:
                break
        
        dlat = ~(result >> 1) if (result & 1) else (result >> 1)
        lat += dlat
        
        # Decode longitude
        result = 0
        shift = 0
        while True:
            b = ord(encoded[index]) - 63
            index += 1
            result |= (b & 0x1f) << shift
            shift += 5
            if b < 0x20:
                break
        
        dlng = ~(result >> 1) if (result & 1) else (result >> 1)
        lng += dlng
        
        coords.append((lat / 1e5, lng / 1e5))
    
    return coords

def parse_zone1_original_routes(kml_path):
    """Parse original Zone 1 routes"""
    tree = ET.parse(kml_path)
    root = tree.getroot()
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    zone1_wards = [1, 2, 3, 4, 5]
    routes = []
    
    for placemark in root.findall('.//kml:Placemark', ns):
        schema_data = placemark.find('.//kml:SchemaData', ns)
        if schema_data is None:
            continue
        
        metadata = {}
        for simple_data in schema_data.findall('kml:SimpleData', ns):
            name = simple_data.get('name')
            value = simple_data.text if simple_data.text else ''
            metadata[name] = value
        
        ward_str = metadata.get('ward', '')
        try:
            ward_num = int(ward_str.replace('Ward_', '').replace('Ward', '').strip())
        except:
            continue
            
        if ward_num not in zone1_wards:
            continue
        
        coords_text = placemark.find('.//kml:coordinates', ns)
        if coords_text is None or not coords_text.text:
            continue
        
        routes.append({
            'name': metadata.get('route_name', 'Unknown'),
            'coords': coords_text.text.strip()
        })
    
    return routes

def generate_comparison_kml():
    """Generate KML comparing original and optimized routes"""
    
    # Load original routes
    print("📂 Reading original routes...")
    original_routes = parse_zone1_original_routes('bmc-routes-all-14092022.kml')
    
    # Load optimized results
    print("📂 Reading optimized results...")
    json_path = 'zone_1_consolidation_test.json'
    try:
        with open(json_path, 'r') as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"❌ Error: {json_path} not found. Run optimization first.")
        return

    kml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <name>Zone 1: Original vs Time-Optimized</name>
    <open>1</open>
    
    <Style id="original">
        <LineStyle>
            <color>ff0000ff</color>
            <width>2</width>
        </LineStyle>
    </Style>
    
    <Style id="optimized">
        <LineStyle>
            <color>ff00ff00</color>
            <width>3</width>
        </LineStyle>
    </Style>
    
    <Folder>
        <name>Original Routes (Red)</name>
        <visibility>1</visibility>
'''
    
    # Add original routes
    for route in original_routes:
        kml_content += f'''
        <Placemark>
            <name>{route['name']}</name>
            <styleUrl>#original</styleUrl>
            <LineString>
                <coordinates>{route['coords']}</coordinates>
            </LineString>
        </Placemark>
'''
    
    kml_content += '''
    </Folder>
    <Folder>
        <name>Optimized Routes (Green)</name>
        <visibility>1</visibility>
'''
    
    # Add optimized routes
    if 'routes' in data:
        for idx, route in enumerate(data['routes']):
            vehicle_label = route.get('vehicleLabel', f'Vehicle {idx+1}')
            
            # Use polyline if available
            coords_str = ""
            if 'routePolyline' in route and 'points' in route['routePolyline']:
                encoded = route['routePolyline']['points']
                coords = decode_polyline(encoded)
                coords_str = ' '.join([f"{lon},{lat},0" for lat, lon in coords])
            
            if coords_str:
                metric_dist = 0
                metric_dur = 0
                if 'metrics' in route:
                    metric_dist = float(route['metrics'].get('travelDistanceMeters', 0)) / 1000.0
                    metric_dur = float(route['metrics'].get('totalDuration', '0s').replace('s', '')) / 60.0
                
                kml_content += f'''
        <Placemark>
            <name>{vehicle_label}</name>
            <description>Distance: {metric_dist:.1f} km | Duration: {metric_dur:.0f} min</description>
            <styleUrl>#optimized</styleUrl>
            <LineString>
                <coordinates>{coords_str}</coordinates>
            </LineString>
        </Placemark>
'''
    
    kml_content += '''
    </Folder>
</Document>
</kml>
'''
    
    output_file = 'zone_1_time_opt_comparison.kml'
    with open(output_file, 'w') as f:
        f.write(kml_content)
    
    print(f"\n✅ Comparison KML created: {output_file}")
    print(f"   Original Routes: {len(original_routes)} (Red)")
    print(f"   Optimized Routes: {len(data.get('routes', []))} (Green)")
    print(f"\n💡 Open {output_file} in Google Earth to compare.")

if __name__ == "__main__":
    generate_comparison_kml()
