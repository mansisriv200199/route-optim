#!/usr/bin/env python3
"""
Route-by-route optimization for Zone 1
Each route optimized individually to preserve all turning points
"""

import xml.etree.ElementTree as ET
import json
import math
import time
import google.auth
from google.auth.transport.requests import Request
import requests
from typing import List, Tuple, Dict
from dataclasses import dataclass

@dataclass
class Route:
    route_name: str
    zone: str
    ward: str
    coordinates: List[Tuple[float, float]]
    distance_km: float = 0.0
    time_min: float = 0.0

def calculate_bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate bearing between two points in degrees"""
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dlon = lon2 - lon1
    x = math.sin(dlon) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
    bearing = math.atan2(x, y)
    return math.degrees(bearing) % 360

def extract_turning_points(coordinates: List[Tuple[float, float]], 
                          angle_threshold: float = 45) -> List[Tuple[float, float]]:
    """Extract turning points where direction changes significantly"""
    if len(coordinates) < 3:
        return coordinates
    
    turning_points = [coordinates[0]]  # Start point
    
    for i in range(1, len(coordinates) - 1):
        prev = coordinates[i-1]
        curr = coordinates[i]
        next_pt = coordinates[i+1]
        
        bearing1 = calculate_bearing(prev[0], prev[1], curr[0], curr[1])
        bearing2 = calculate_bearing(curr[0], curr[1], next_pt[0], next_pt[1])
        
        angle_diff = abs(bearing1 - bearing2)
        if angle_diff > 180:
            angle_diff = 360 - angle_diff
        
        if angle_diff >= angle_threshold:
            turning_points.append(curr)
    
    turning_points.append(coordinates[-1])  # End point
    return turning_points

def parse_zone1_routes(kml_path: str) -> List[Route]:
    """Parse Zone 1 routes from KML"""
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
        
        # Check if Zone 1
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
        
        coordinates = []
        for coord_str in coords_text.text.strip().split():
            parts = coord_str.split(',')
            if len(parts) >= 2:
                lon, lat = float(parts[0]), float(parts[1])
                coordinates.append((lat, lon))
       
        route = Route(
            route_name=metadata.get('route_name', ''),
            zone=metadata.get('zone', ''),
            ward=metadata.get('ward', ''),
            coordinates=coordinates
        )
        routes.append(route)
    
    return routes

def optimize_single_route(route: Route, route_idx: int) -> Dict:
    """Optimize a single route preserving all turning points"""
    print(f"\n🔧 Optimizing {route.route_name}...")
    
    # Extract turning points
    turning_points = extract_turning_points(route.coordinates, angle_threshold=45)
    print(f"   Original points: {len(route.coordinates)}, Turning points: {len(turning_points)}")
    
    if len(turning_points) < 2:
        print(f"   ⚠️  Route too short, skipping")
        return None
    
    start_point = turning_points[0]
    end_point = turning_points[-1]
    
    # Create shipments for each turning point (except start)
    shipments = []
    for idx, (lat, lon) in enumerate(turning_points[1:]):  # Skip first point (it's the start)
        shipments.append({
            "deliveries": [{
                "arrivalWaypoint": {
                    "location": {
                        "latLng": {
                            "latitude": lat,
                            "longitude": lon
                        }
                    }
                },
                "duration": "30s"
            }],
            "label": f"point_{idx}"
        })
    
    # Create single vehicle with original start/end
    vehicles = [{
        "startWaypoint": {
            "location": {
                "latLng": {
                    "latitude": start_point[0],
                    "longitude": start_point[1]
                }
            }
        },
        "endWaypoint": {
            "location": {
                "latLng": {
                    "latitude": end_point[0],
                    "longitude": end_point[1]
                }
            }
        },
        "travelMode": "DRIVING",
        "label": f"vehicle_{route_idx}"
    }]
    
    # Build API request
    request_body = {
        "model": {
            "shipments": shipments,
            "vehicles": vehicles
        },
        "searchMode": "RETURN_FAST",
        "populatePolylines": True
    }
    
    # Call API
    try:
        credentials, project = google.auth.default(
            scopes=['https://www.googleapis.com/auth/cloud-platform']
        )
        credentials.refresh(Request())
        access_token = credentials.token
    except Exception as e:
        print(f"   ❌ Failed to get OAuth token: {e}")
        return None
    
    url = "https://routeoptimization.googleapis.com/v1/projects/waste-route-analysis:optimizeTours"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {access_token}"
    }
    
    response = requests.post(url, headers=headers, json=request_body)
    
    if response.status_code != 200:
        print(f"   ❌ API Error: {response.status_code}")
        print(f"   {response.text[:200]}")
        return None
    
    result = response.json()
    print(f"   ✅ Optimized")
    
    return result

def generate_comparison_kml(routes: List[Route], optimized_results: List[Dict], output_file: str):
    """Generate KML with original and optimized routes"""
    
    kml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <name>Zone 1: Route-by-Route Optimization</name>
    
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
    for route in routes:
        coords_str = ' '.join([f"{lon},{lat},0" for lat, lon in route.coordinates])
        kml_content += f'''
        <Placemark>
            <name>{route.route_name}</name>
            <styleUrl>#original</styleUrl>
            <LineString>
                <coordinates>{coords_str}</coordinates>
            </LineString>
        </Placemark>
'''
    
    kml_content += '''
    </Folder>
    <Folder>
        <name>Optimized Routes (Green)</name>
'''
    
    # Add optimized routes
    for idx, (route, result) in enumerate(zip(routes, optimized_results)):
        if result is None or 'routes' not in result:
            continue
        
        for opt_route in result.get('routes', []):
            # Extract polyline if available
            polyline = opt_route.get('routePolyline', {})
            if 'points' in polyline:
                # Decode polyline (simplified - just use transitions for now)
                transitions = opt_route.get('transitions', [])
                coords = []
                for trans in transitions:
                    if 'startLocation' in trans:
                        loc = trans['startLocation']['latLng']
                        coords.append((loc['latitude'], loc['longitude']))
                
                coords_str = ' '.join([f"{lon},{lat},0" for lat, lon in coords])
                
                kml_content += f'''
        <Placemark>
            <name>{route.route_name} - Optimized</name>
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
    
    with open(output_file, 'w') as f:
        f.write(kml_content)
    
    print(f"\n✅ Comparison KML: {output_file}")

def main():
    print("="*60)
    print("ZONE 1: ROUTE-BY-ROUTE OPTIMIZATION")
    print("="*60)
    
    # Parse Zone 1 routes
    routes = parse_zone1_routes('bmc-routes-all-14092022.kml')
    print(f"\n📂 Found {len(routes)} routes in Zone 1")
    
    # Optimize each route
    optimized_results = []
    for idx, route in enumerate(routes):
        result = optimize_single_route(route, idx)
        optimized_results.append(result)
        
        # Small delay to avoid rate limits
        time.sleep(0.5)
    
    # Save results
    output_data = {
        'routes': [r.route_name for r in routes],
        'results': optimized_results
    }
    
    with open('zone1_route_by_route_results.json', 'w') as f:
        json.dump(output_data, f, indent=2)
    
    # Generate comparison KML
    generate_comparison_kml(routes, optimized_results, 'zone1_route_by_route_comparison.kml')
    
    # Summary
    successful = sum(1 for r in optimized_results if r is not None)
    print(f"\n📊 Summary:")
    print(f"   Total routes: {len(routes)}")
    print(f"   Successfully optimized: {successful}")
    print(f"   Failed: {len(routes) - successful}")
    print(f"\n💡 Open zone1_route_by_route_comparison.kml to review")

if __name__ == "__main__":
    main()
