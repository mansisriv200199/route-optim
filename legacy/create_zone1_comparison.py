#!/usr/bin/env python3
"""
Create Zone 1 comparison KML with old (red) and new (green) routes
"""

import xml.etree.ElementTree as ET
import json

def create_zone1_comparison():
    """Create combined KML for Zone 1 with old and new routes"""
    
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    # KML header with styles
    kml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <name>Zone 1: Original vs Optimized Routes</name>
    <description>Red = Original Routes (23) | Green = Optimized Routes (19)</description>
    
    <Style id="original_route">
        <LineStyle>
            <color>ff0000ff</color>
            <width>2</width>
        </LineStyle>
    </Style>
    
    <Style id="optimized_route">
        <LineStyle>
            <color>ff00ff00</color>
            <width>3</width>
        </LineStyle>
    </Style>
    
    <Folder>
        <name>Original Routes (Red) - Baseline: 23 routes</name>
'''
    
    # Parse original routes - Zone 1 only
    print("📂 Reading original Zone 1 routes...")
    tree = ET.parse('bmc-routes-all-14092022.kml')
    root = tree.getroot()
    
    zone1_wards = [1, 2, 3, 4, 5]
    original_count = 0
    
    for placemark in root.findall('.//kml:Placemark', ns):
        schema_data = placemark.find('.//kml:SchemaData', ns)
        if schema_data is None:
            continue
            
        metadata = {}
        for simple_data in schema_data.findall('kml:SimpleData', ns):
            name = simple_data.get('name')
            value = simple_data.text if simple_data.text else ''
            metadata[name] = value
        
        # Check if Zone 1
        ward_str = metadata.get('ward', '')
        try:
            ward_num = int(ward_str.replace('Ward_', '').replace('Ward', '').strip())
        except:
            continue
            
        if ward_num not in zone1_wards:
            continue
        
        # Extract coordinates
        coords_text = placemark.find('.//kml:coordinates', ns)
        if coords_text is None or not coords_text.text:
            continue
        
        route_name = metadata.get('route_name', 'Unknown')
        zone = metadata.get('zone', 'Unknown')
        
        kml_content += f'''
        <Placemark>
            <name>{route_name}</name>
            <description>Ward {ward_num} - ORIGINAL ROUTE</description>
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
    
    <Folder>
        <name>Optimized Routes (Green) - Optimized: 19 routes</name>
'''
    
    # Read optimized Zone 1 routes
    print("📂 Reading optimized Zone 1 routes...")
    if not ET.parse('zone_1_test_final.kml'):
        print("⚠️  zone_1_test_final.kml not found")
        return
        
    opt_tree = ET.parse('zone_1_test_final.kml')
    opt_root = opt_tree.getroot()
    
    optimized_count = 0
    for placemark in opt_root.findall('.//kml:Placemark', ns):
        name = placemark.find('kml:name', ns)
        desc = placemark.find('kml:description', ns)
        coords = placemark.find('.//kml:coordinates', ns)
        
        if coords is not None and coords.text:
            route_name = name.text if name is not None else f'Optimized Route {optimized_count+1}'
            description = desc.text if desc is not None else ''
            
            kml_content += f'''
        <Placemark>
            <name>{route_name}</name>
            <description>{description} - OPTIMIZED ROUTE</description>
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
    output_file = 'zone_1_comparison.kml'
    with open(output_file, 'w') as f:
        f.write(kml_content)
    
    print(f"\n✅ Comparison KML created: {output_file}")
    print(f"   📍 Original routes: {original_count} (red)")
    print(f"   📍 Optimized routes: {optimized_count} (green)")
    print(f"   🔻 Reduction: {original_count - optimized_count} vehicles ({(1-optimized_count/original_count)*100:.1f}%)")
    print(f"\n💡 Open {output_file} in Google Earth to compare")

if __name__ == "__main__":
    create_zone1_comparison()
