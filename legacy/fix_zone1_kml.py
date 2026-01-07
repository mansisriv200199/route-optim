#!/usr/bin/env python3
"""
Generate proper comparison KML from optimization results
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

def parse_zone1_routes(kml_path):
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
            'name': metadata.get('route_name', ''),
            'coords': coords_text.text.strip()
        })
    
    return routes

def generate_kml():
    """Generate comparison KML with decoded polylines"""
    
    # Load original routes
    original_routes = parse_zone1_routes('bmc-routes-all-14092022.kml')
    
    # Load optimization results
    with open('zone1_route_by_route_results.json', 'r') as f:
        data = json.load(f)
    
    kml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <name>Zone 1: Original vs Optimized (Fixed)</name>
    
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
'''
    
    # Add optimized routes
    route_names = data['routes']
    results = data['results']
    
    for route_name, result in zip(route_names, results):
        if result is None or 'routes' not in result:
            continue
        
        for opt_route in result['routes']:
            if 'routePolyline' in opt_route and 'points' in opt_route['routePolyline']:
                # Decode the polyline
                encoded = opt_route['routePolyline']['points']
                coords = decode_polyline(encoded)
                
                # Convert to KML format
                coords_str = ' '.join([f"{lon},{lat},0" for lat, lon in coords])
                
                kml_content += f'''
        <Placemark>
            <name>{route_name} - Optimized</name>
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
    
    with open('zone1_final_comparison.kml', 'w') as f:
        f.write(kml_content)
    
    print(f"✅ Fixed KML created: zone1_final_comparison.kml")
    print(f"   Original routes: {len(original_routes)} (red)")
    print(f"   Optimized routes: {sum(1 for r in results if r is not None)} (green)")

if __name__ == "__main__":
    generate_kml()
