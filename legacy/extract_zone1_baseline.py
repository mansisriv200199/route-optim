#!/usr/bin/env python3
"""
Generate KML containing ONLY original Zone 1 routes
"""

import xml.etree.ElementTree as ET

def generate_zone1_baseline_kml():
    print("📂 Extracting Zone 1 baseline routes...")
    tree = ET.parse('bmc-routes-all-14092022.kml')
    root = tree.getroot()
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    zone1_count = 0
    kml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <name>Zone 1: Original Routes ONLY</name>
    <open>1</open>
    
    <Style id="baseline">
        <LineStyle>
            <color>ff0000ff</color> <!-- RED -->
            <width>3</width>
        </LineStyle>
    </Style>
    
    <Folder>
        <name>Original Routes (Zone 1)</name>
'''
    
    for placemark in root.findall('.//kml:Placemark', ns):
        schema = placemark.find('.//kml:SchemaData', ns)
        if not schema: continue
        
        meta = {d.get('name'): d.text for d in schema.findall('kml:SimpleData', ns)}
        ward_raw = meta.get('ward', '')
        route_name = meta.get('route_name', 'Unknown')
        
        is_zone1 = False
        try:
            w_clean = int(ward_raw.replace('Ward_', '').replace('Ward', '').strip())
            if w_clean in [1, 2, 3, 4, 5]:
                is_zone1 = True
        except:
            pass
            
        if is_zone1:
            zone1_count += 1
            coords = placemark.find('.//kml:coordinates', ns).text.strip()
            
            kml_content += f'''
        <Placemark>
            <name>{route_name} ({ward_raw})</name>
            <description>Ward: {ward_raw}</description>
            <styleUrl>#baseline</styleUrl>
            <LineString><coordinates>{coords}</coordinates></LineString>
        </Placemark>'''
            
    kml_content += '''
    </Folder>
</Document>
</kml>'''
    
    filename = 'zone1_original_only.kml'
    with open(filename, 'w') as f:
        f.write(kml_content)
        
    print(f"✅ Generated: {filename}")
    print(f"📊 Verified count: {zone1_count} routes")

if __name__ == "__main__":
    generate_zone1_baseline_kml()
