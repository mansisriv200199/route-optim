#!/usr/bin/env python3
"""
Create a combined KML showing original routes (red) vs optimized routes (green)
"""

import xml.etree.ElementTree as ET
from pathlib import Path

# Zone to Ward mapping (same as optimization script)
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

EXCLUDED_WARDS = [7, 9, 14, 17, 22, 23, 24, 29, 33, 34, 35, 40, 41, 42, 43]

def get_ward_number(ward_str):
    """Extract ward number from ward string"""
    if not ward_str:
        return 0
    ward_num_str = ward_str.replace('Ward_', '').replace('Ward', '').strip()
    try:
        return int(ward_num_str)
    except ValueError:
        return 0

def create_combined_kml():
    """Create combined KML with original and optimized routes"""
    
    # KML header with styles
    kml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <name>Route Optimization Comparison - All Zones</name>
    <description>Red = Original Routes | Green = Optimized Routes</description>
    
    <!-- Original Routes Style (Red) -->
    <Style id="original_route">
        <LineStyle>
            <color>ff0000ff</color>
            <width>2</width>
        </LineStyle>
    </Style>
    
    <!-- Optimized Routes Style (Green) -->
    <Style id="optimized_route">
        <LineStyle>
            <color>ff00ff00</color>
            <width>3</width>
        </LineStyle>
    </Style>
    
    <!-- Folder for Original Routes -->
    <Folder>
        <name>Original Routes (Red)</name>
        <description>Baseline routes before optimization</description>
'''
    
    # Parse original routes
    print("📂 Reading original routes...")
    tree = ET.parse('bmc-routes-all-14092022.kml')
    root = tree.getroot()
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    original_count = 0
    for placemark in root.findall('.//kml:Placemark', ns):
        schema_data = placemark.find('.//kml:SchemaData', ns)
        if schema_data is None:
            continue
            
        # Extract metadata
        metadata = {}
        for simple_data in schema_data.findall('kml:SimpleData', ns):
            name = simple_data.get('name')
            value = simple_data.text if simple_data.text else ''
            metadata[name] = value
        
        # Check if this route should be included
        ward_num = get_ward_number(metadata.get('ward', ''))
        if ward_num in EXCLUDED_WARDS:
            continue
        
        # Check if ward is in any zone
        included = False
        for zone_id, wards in ZONE_WARDS.items():
            if ward_num in wards:
                included = True
                break
        
        if not included:
            continue
        
        # Extract coordinates
        coords_text = placemark.find('.//kml:coordinates', ns)
        if coords_text is None or not coords_text.text:
            continue
        
        route_name = metadata.get('route_name', 'Unknown')
        zone = metadata.get('zone', 'Unknown')
        ward = metadata.get('ward', 'Unknown')
        
        kml_content += f'''
        <Placemark>
            <name>{route_name}</name>
            <description>Zone: {zone}, Ward: {ward} (ORIGINAL)</description>
            <styleUrl>#original_route</styleUrl>
            <LineString>
                <coordinates>
                    {coords_text.text.strip()}
                </coordinates>
            </LineString>
        </Placemark>
'''
        original_count += 1
    
    kml_content += '''
    </Folder>
    
    <!-- Folder for Optimized Routes -->
    <Folder>
        <name>Optimized Routes (Green)</name>
        <description>Optimized routes after algorithmic optimization</description>
'''
    
    # Read all optimized zone KML files
    print("📂 Reading optimized routes...")
    optimized_count = 0
    for zone_id in sorted(ZONE_WARDS.keys()):
        kml_file = f'zone_{zone_id}_optimized_routes.kml'
        if not Path(kml_file).exists():
            print(f"   ⚠️  Skipping Zone {zone_id}: {kml_file} not found")
            continue
        
        # Parse optimized zone KML
        zone_tree = ET.parse(kml_file)
        zone_root = zone_tree.getroot()
        
        for placemark in zone_root.findall('.//kml:Placemark', ns):
            name = placemark.find('kml:name', ns)
            desc = placemark.find('kml:description', ns)
            coords = placemark.find('.//kml:coordinates', ns)
            
            if coords is not None and coords.text:
                route_name = name.text if name is not None else f'Zone {zone_id} Route'
                description = desc.text if desc is not None else ''
                
                kml_content += f'''
        <Placemark>
            <name>{route_name}</name>
            <description>Zone {zone_id} - {description} (OPTIMIZED)</description>
            <styleUrl>#optimized_route</styleUrl>
            <LineString>
                <coordinates>
                    {coords.text.strip()}
                </coordinates>
            </LineString>
        </Placemark>
'''
                optimized_count += 1
    
    kml_content += '''
    </Folder>
</Document>
</kml>
'''
    
    # Write combined KML
    output_file = 'comparison_all_zones.kml'
    with open(output_file, 'w') as f:
        f.write(kml_content)
    
    print(f"\n✅ Combined KML created: {output_file}")
    print(f"   📍 Original routes: {original_count} (red)")
    print(f"   📍 Optimized routes: {optimized_count} (green)")
    print(f"\n💡 Open in Google Earth to view side-by-side comparison")

if __name__ == "__main__":
    create_combined_kml()
