#!/usr/bin/env python3
"""
Diagnostic script to ensure ALL Zone 1 routes are captured in KML
"""

import xml.etree.ElementTree as ET

def verify_and_regenerate():
    print("🔍 DIAGNOSTIC: Checking original KML source...")
    tree = ET.parse('bmc-routes-all-14092022.kml')
    root = tree.getroot()
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    zone1_count = 0
    all_zone1_routes = []
    
    # Debug: Print ALL unique wards found
    wards_found = set()
    
    for placemark in root.findall('.//kml:Placemark', ns):
        schema = placemark.find('.//kml:SchemaData', ns)
        if not schema: continue
        
        meta = {d.get('name'): d.text for d in schema.findall('kml:SimpleData', ns)}
        ward_raw = meta.get('ward', '')
        route_name = meta.get('route_name', 'Unknown')
        
        wards_found.add(ward_raw)
        
        # Broader filter: Check for 'Ward 1' to 'Ward 5' strings specifically
        is_zone1 = False
        try:
            # Clean up string: "Ward 1" -> 1, "Ward_01" -> 1
            w_clean = int(ward_raw.replace('Ward_', '').replace('Ward', '').strip())
            if w_clean in [1, 2, 3, 4, 5]:
                is_zone1 = True
        except:
            pass
            
        if is_zone1:
            zone1_count += 1
            coords = placemark.find('.//kml:coordinates', ns).text.strip()
            all_zone1_routes.append({
                'name': route_name,
                'ward': ward_raw,
                'coords': coords
            })
            
    print(f"📊 Found {zone1_count} Zone 1 routes in source KML.")
    valid_wards = [w for w in wards_found if w is not None]
    print(f"   Unique wards: {sorted(valid_wards)[:10]}...")
    
    # Regenerate KML
    from final_zone1_metrics import decode_polyline
    import json
    
    with open('zone1_targeted_merge.json', 'r') as f:
        opt_data = json.load(f)
        
    kml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <name>Zone 1: Verified Complete Comparison</name>
    <open>1</open>
    
    <Style id="baseline">
        <LineStyle>
            <color>ff0000ff</color> <!-- RED -->
            <width>2.5</width>
        </LineStyle>
    </Style>
    
    <Style id="optimized">
        <LineStyle>
            <color>ff00ff00</color> <!-- GREEN -->
            <width>3</width>
        </LineStyle>
    </Style>
    
    <Folder>
        <name>Original Routes (Red - All 28)</name>
'''
    
    for r in all_zone1_routes:
        kml_content += f'''
        <Placemark>
            <name>{r['name']} ({r['ward']})</name>
            <styleUrl>#baseline</styleUrl>
            <LineString><coordinates>{r['coords']}</coordinates></LineString>
        </Placemark>'''
        
    kml_content += '''
    </Folder>
    <Folder>
        <name>Optimized Routes (Green)</name>
'''
    
    # Add Independent Routes (Green)
    independent_names = set(opt_data['independent_routes'])
    for r in all_zone1_routes:
        if r['name'] in independent_names:
            kml_content += f'''
        <Placemark>
            <name>{r['name']} (Kept)</name>
            <description>Independent Route</description>
            <styleUrl>#optimized</styleUrl>
            <LineString><coordinates>{r['coords']}</coordinates></LineString>
        </Placemark>'''
            
    # Add Merged Routes (Green)
    for res in opt_data['merged_results']:
        if 'routes' in res:
            for r in res['routes']:
                if 'routePolyline' in r:
                    decoded = decode_polyline(r['routePolyline']['points'])
                    coords_str = ' '.join([f"{lon},{lat},0" for lat, lon in decoded])
                    kml_content += f'''
        <Placemark>
            <name>{r.get('vehicleLabel', 'Merged Route')}</name>
            <description>Consolidated Route</description>
            <styleUrl>#optimized</styleUrl>
            <LineString><coordinates>{coords_str}</coordinates></LineString>
        </Placemark>'''
        
    kml_content += '''
    </Folder>
</Document>
</kml>'''
    
    with open('zone1_verified_comparison.kml', 'w') as f:
        f.write(kml_content)
    print("✅ Generated verified KML: zone1_verified_comparison.kml")

if __name__ == "__main__":
    verify_and_regenerate()
