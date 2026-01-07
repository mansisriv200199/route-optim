#!/usr/bin/env python3
"""
Targeted Route Merging for Zone 1
Identifies overlapping/short routes and merges them using Google Optimization API.
Keeps efficient routes unchanged to preserve coverage.
"""

import math
import json
import time
import requests
import google.auth
import xml.etree.ElementTree as ET
from google.auth.transport.requests import Request
from typing import List, Tuple, Dict, Set
from dataclasses import dataclass
from optimize_routes import parse_kml_routes, Route, get_all_coordinates

# Parameters
MERGE_DISTANCE_THRESHOLD_KM = 0.5  # Routes closer than 500m are candidates
SHORT_ROUTE_THRESHOLD_KM = 5.0    # Routes shorter than 5km are merge candidates
MAX_MERGE_GROUP_SIZE = 2          # Max routes to merge (Limit to 2 for ~30% reduction target)

def calculate_centroid(coords: List[Tuple[float, float]]) -> Tuple[float, float]:
    """Calculate centroid of a route"""
    if not coords:
        return (0, 0)
    lat_sum = sum(c[0] for c in coords)
    lon_sum = sum(c[1] for c in coords)
    return (lat_sum / len(coords), lon_sum / len(coords))

def haversine_distance(pt1: Tuple[float, float], pt2: Tuple[float, float]) -> float:
    """Calculate Haversine distance in km"""
    lat1, lon1 = pt1
    lat2, lon2 = pt2
    R = 6371  # Earth radius in km
    
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

def find_merge_groups(routes: List[Route]) -> Tuple[List[List[Route]], List[Route]]:
    """Identify groups of routes to merge and routes to keep independent"""
    
    # Calculate route metrics
    route_metrics = []
    for r in routes:
        centroid = calculate_centroid(r.coordinates)
        length = 0
        for i in range(len(r.coordinates)-1):
            length += haversine_distance(r.coordinates[i], r.coordinates[i+1])
        
        route_metrics.append({
            'route': r,
            'centroid': centroid,
            'length': length
        })
    
    # Identify overlap candidates
    merged_indices = set()
    merge_groups = []
    
    # 1. Group very close routes
    for i in range(len(routes)):
        if i in merged_indices:
            continue
            
        current_group = [i]
        base = route_metrics[i]
        
        # Find best partners
        candidates = []
        for j in range(len(routes)):
            if i == j or j in merged_indices:
                continue
                
            other = route_metrics[j]
            dist = haversine_distance(base['centroid'], other['centroid'])
            
            if dist < MERGE_DISTANCE_THRESHOLD_KM or (base['length'] < SHORT_ROUTE_THRESHOLD_KM and other['length'] < SHORT_ROUTE_THRESHOLD_KM):
                candidates.append((j, dist))
        
        # Sort by distance and pick top matches
        candidates.sort(key=lambda x: x[1])
        
        for idx, _ in candidates:
            if len(current_group) < MAX_MERGE_GROUP_SIZE:
                current_group.append(idx)
        
        if len(current_group) > 1:
            group_routes = [routes[idx] for idx in current_group]
            merge_groups.append(group_routes)
            merged_indices.update(current_group)
    
    # Identify independent routes
    independent_routes = []
    for i in range(len(routes)):
        if i not in merged_indices:
            independent_routes.append(routes[i])
            
    return merge_groups, independent_routes

# ... (Previous code remains)

def optimize_group(group: List[Route], group_id: int) -> Dict:
    """Optimize a group of routes (Target: 1 vehicle) with sampling"""
    print(f"   🚜 Optimizing Group {group_id} ({len(group)} routes)...")
    
    # Combine all coordinates (NO SAMPLING for max precision)
    all_points = []
    for r in group:
        all_points.extend(r.coordinates)
    
    print(f"      Points: {len(all_points)} (Full Precision)")

    # Create shipments (sampled points)
    shipments = []
    for idx, (lat, lon) in enumerate(all_points):
        shipments.append({
            "deliveries": [{
                "arrivalWaypoint": {
                    "location": {"latLng": {"latitude": lat, "longitude": lon}}
                },
                "duration": "10s"
            }],
            "loadDemands": {"weight": {"amount": "1"}},
            "label": f"pt_{idx}"
        })
    
    # Create ONE vehicle
    vehicles = [{
        "startWaypoint": {
            "location": {"latLng": {"latitude": group[0].coordinates[0][0], "longitude": group[0].coordinates[0][1]}}
        },
        "endWaypoint": {
            "location": {"latLng": {"latitude": group[-1].coordinates[-1][0], "longitude": group[-1].coordinates[-1][1]}}
        },
        "loadLimits": {"weight": {"maxLoad": len(all_points) + 500}}, # High capacity
        "costPerKilometer": 1.0,
        "costPerHour": 60.0,
        "travelMode": "DRIVING",
        "label": f"merged_vehicle_{group_id}"
    }]
    
    # API Request
    request_body = {
        "model": {
            "shipments": shipments,
            "vehicles": vehicles,
            "globalStartTime": "2026-01-06T06:00:00Z",
            "globalEndTime": "2026-01-07T06:00:00Z"
        },
        "searchMode": "RETURN_FAST",
        "populatePolylines": True,
        "timeout": "120s"
    }
    
    # ... (API call logic remains same)
    try:
        credentials, _ = google.auth.default()
        credentials.refresh(Request())
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {credentials.token}"
        }
        url = "https://routeoptimization.googleapis.com/v1/projects/waste-route-analysis:optimizeTours"
        response = requests.post(url, headers=headers, json=request_body)
        
        if response.status_code == 200:
            return response.json()
        else:
            print(f"      ❌ Failed: {response.text[:100]}")
            return None
    except Exception as e:
        print(f"      ❌ Error: {e}")
        return None

def main():
    print("="*60)
    print("TARGETED ROUTE MERGING - ALL 14 ZONES")
    print("="*60)
    
    # Parse ALL routes
    # Using simple parser since we need raw association to zones
    tree = ET.parse('bmc-routes-all-14092022.kml')
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    # Zone to Ward Mapping from optimize_routes.py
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
    
    # Invert to Ward -> Zone
    WARD_TO_ZONE = {}
    for z, wards in ZONE_WARDS.items():
        for w in wards:
            WARD_TO_ZONE[w] = z

    # Initialize container
    zone_routes = {i: [] for i in range(1, 15)}

    print("📂 Categorizing routes by Zone...")
    for placemark in tree.findall('.//kml:Placemark', ns):
        schema = placemark.find('.//kml:SchemaData', ns)
        if not schema: continue
        meta = {d.get('name'): d.text for d in schema.findall('kml:SimpleData', ns)}
        
        try:
            ward = int(meta.get('ward', '').replace('Ward_', '').replace('Ward', '').strip())
            
            # Use strict mapping
            zone_id = WARD_TO_ZONE.get(ward)
            
            if zone_id and zone_id in zone_routes:
                # Reconstruct Route object
                coords_text = placemark.find('.//kml:coordinates', ns).text.strip()
                coords = []
                for pt in coords_text.split():
                    parts = pt.split(',')
                    coords.append((float(parts[1]), float(parts[0])))
                    
                route = Route(
                    route_name=meta.get('route_name'),
                    zone=str(zone_id),
                    ward=str(ward),
                    coordinates=coords
                )
                zone_routes[zone_id].append(route)
        except:
            continue
            
    # Process Each Zone
    total_savings = 0
    
    for z_id in sorted(zone_routes.keys()):
        # SKIP ZONE 1 (Already done and verified)
        if z_id == 1:
            print(f"⏩ Zone 1 already completed. Skipping.")
            continue
            
        routes = zone_routes[z_id]
        if not routes: 
            print(f"\n⚠️  Zone {z_id}: No routes found")
            continue
            
        print(f"\n🌍 PROCESSING ZONE {z_id} ({len(routes)} routes)...")
        
        # 1. Identify Groups
        merge_groups, independent_routes_list = find_merge_groups(routes) # Renamed to avoid conflict with set below
        
        # Convert independent routes to a set of names for easier manipulation
        independent_routes_set = {r.route_name for r in independent_routes_list}

        if not merge_groups:
            print(f"   No merge opportunities found. Skipping optimization.")
            # Save results for this zone, all routes are independent
            output_data = {
                'zone_id': z_id,
                'independent_routes': list(independent_routes_set),
                'merged_results': []
            }
            with open(f'zone_{z_id}_targeted_merge.json', 'w') as f:
                json.dump(output_data, f, indent=2)
            continue
            
        # --- STRICT 30% REDUCTION CAP ---
        # Goal: Do not save more than 30% of vehicles
        # Each merge group (pair of 2) saves exactly 1 vehicle.
        # So Max Merges = floor(Baseline * 0.30)
        
        baseline_count = len(routes)
        max_vehicles_saved = math.floor(baseline_count * 0.30)
        
        # Sort groups by "mergability" (shortest combined length is a good proxy for efficiency)
        # Actually, find_merge_groups returns them in order of discovery.
        # Let's trust the distance heuristic used there.
        
        if len(merge_groups) > max_vehicles_saved:
            print(f"   ⚠️  Capping merges to enforce 30% limit ({max_vehicles_saved} saved max).")
            # Take the first N groups (which tend to be the closest pairs)
            accepted_groups = merge_groups[:max_vehicles_saved]
            rejected_groups = merge_groups[max_vehicles_saved:]
            
            # Move rejected group routes back to independent pool
            for grp in rejected_groups:
                for r in grp:
                    independent_routes_set.add(r.route_name)
                    
            merge_groups = accepted_groups
        else:
            pct_saved = (len(merge_groups) / baseline_count) * 100
            print(f"   Targeting {len(merge_groups)} merges ({pct_saved:.1f}% reduction). Safe.")

        print(f"   Final Plan: {len(merge_groups)} merge groups, {len(independent_routes_set)} independent routes.")

        if not merge_groups:
            print(f"   No merge opportunities found. Skipping optimization.")
            # Save empty result
            output_data = {
                'zone_id': z_id,
                'independent_routes': list(independent_routes_set),
                'merged_results': []
            }
            with open(f'zone_{z_id}_targeted_merge.json', 'w') as f:
                json.dump(output_data, f, indent=2)
            continue
        
        # 2. Optimize Groups
        merged_results = []
        if merge_groups:
            print(f"   Targeting {len(merge_groups)} merge groups ({sum(len(g) for g in merge_groups)} routes)...")
            for idx, group in enumerate(merge_groups):
                result = optimize_group(group, idx)
                if result:
                    merged_results.append(result)
                time.sleep(1) # Rate limit
            
        # 3. Save Zone Result
        output_data = {
            'zone_id': z_id,
            'independent_routes': list(independent_routes_set),
            'merged_results': merged_results
        }
        
        with open(f'output/zone_data/zone_{z_id}_targeted_merge.json', 'w') as f:
            json.dump(output_data, f, indent=2)
            
        # Calculate Zone Savings
        initial = len(routes)
        final = len(independent_routes_set) + len(merged_results)
        saved = initial - final
        total_savings += saved
        print(f"   ✅ Zone {z_id} Done: {initial} -> {final} vehicles ({saved} saved)")
        
    print("\n" + "="*60)
    print(f"🎉 GRAND TOTAL: {total_savings} VEHICLES SAVED")
    print("="*60)
    # Generate KML later using a helper script since this is getting long


def generate_hybrid_kml(all_routes, independent, merged_results):
    from fix_zone1_kml import decode_polyline
    
    kml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <name>Zone 1: Targeted Merging Results</name>
    <open>1</open>
    
    <Style id="independent">
        <LineStyle>
            <color>ff0000ff</color> <!-- Red -->
            <width>2</width>
        </LineStyle>
    </Style>
    
    <Style id="merged">
        <LineStyle>
            <color>ff00ff00</color> <!-- Green -->
            <width>3</width>
        </LineStyle>
    </Style>
    
    <Folder>
        <name>Independent Routes (Unchanged)</name>
'''
    
    # Add independent routes (unchanged)
    for route in independent:
        coords_str = ' '.join([f"{lon},{lat},0" for lat, lon in route.coordinates])
        kml_content += f'''
        <Placemark>
            <name>{route.route_name}</name>
            <description>Kept original (no merge needed)</description>
            <styleUrl>#independent</styleUrl>
            <LineString>
                <coordinates>{coords_str}</coordinates>
            </LineString>
        </Placemark>
'''
    
    kml_content += '''
    </Folder>
    <Folder>
        <name>Merged Routes (Optimized)</name>
'''
    
    # Add merged optimized routes
    for result in merged_results:
        if 'routes' in result:
            for route_data in result['routes']:
                if 'routePolyline' in route_data and 'points' in route_data['routePolyline']:
                    encoded = route_data['routePolyline']['points']
                    coords = decode_polyline(encoded)
                    coords_str = ' '.join([f"{lon},{lat},0" for lat, lon in coords])
                    
                    kml_content += f'''
        <Placemark>
            <name>{route_data.get('vehicleLabel', 'Merged Route')}</name>
            <description>Consolidated Route</description>
            <styleUrl>#merged</styleUrl>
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
    
    with open('zone1_targeted_merge.kml', 'w') as f:
        f.write(kml_content)
    print("✅ Created zone1_targeted_merge.kml")

if __name__ == "__main__":
    main()
