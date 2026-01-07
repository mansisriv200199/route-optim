#!/usr/bin/env python3
"""
Route Optimization Script - Phase 2
Optimizes waste collection routes using Google Route Optimization API at zone level.
"""

import xml.etree.ElementTree as ET
import math
import json
import requests
import csv
import time
from typing import List, Tuple, Dict
from dataclasses import dataclass
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
import google.auth

# Configuration
API_KEY = "AIzaSyAg992i-temaW1puj_KVmOgSrhQh_tDb_M"
ROUTES_KML = "bmc-routes-all-14092022.kml"
BASELINE_CSV = "baseline_route_metrics.csv"

# Zone to Ward mapping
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

# Excluded wards (Old Bhopal)
EXCLUDED_WARDS = [7, 9, 14, 17, 22, 23, 24, 29, 33, 34, 35, 40, 41, 42, 43]

# Optimization parameters
COST_PER_HOUR = 100.0  # High cost to minimize time
COST_PER_KM = 0.0  # Distance doesn't matter, only time
FIXED_COST_PER_VEHICLE = 50.0  # Moderate fixed cost
MAX_VEHICLE_REDUCTION_PCT = 0.20  # Target 20% reduction per zone
GLOBAL_DURATION_COST = 100.0  # Penalize total time across all vehicles


@dataclass
class Route:
    """Represents a waste collection route"""
    route_name: str
    zone: str
    ward: str
    coordinates: List[Tuple[float, float]]  # (lat, lon)
    distance_km: float = 0.0
    time_min: float = 0.0


def get_all_coordinates(routes: List[Route]) -> List[Tuple[float, float]]:
    """Extract ALL coordinates from all routes (no sampling)"""
    all_coords = []
    for route in routes:
        all_coords.extend(route.coordinates)
    return all_coords


def parse_kml_routes(kml_path: str) -> List[Route]:
    """Parse routes from KML file"""
    tree = ET.parse(kml_path)
    root = tree.getroot()
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    routes = []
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
        
        # Extract coordinates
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
    
    print(f"📂 Parsed {len(routes)} routes from KML")
    return routes


def load_baseline_metrics(csv_path: str) -> Dict[str, Dict]:
    """Load baseline metrics from CSV"""
    metrics = {}
    with open(csv_path) as f:
        reader = csv.DictReader(f)
        for row in reader:
            route_name = row['route_name']
            metrics[route_name] = {
                'distance_km': float(row['distance_km']) if row['distance_km'] else 0,
                'time_min': float(row['time_min']) if row['time_min'] else 0
            }
    return metrics


def get_ward_number(ward_str: str) -> int:
    """Extract ward number from ward string like 'Ward_06' or 'Ward_6'"""
    if not ward_str:
        return 0
    # Remove 'Ward_' prefix and convert to int
    ward_num_str = ward_str.replace('Ward_', '').replace('Ward', '').strip()
    try:
        return int(ward_num_str)
    except ValueError:
        return 0


def group_routes_by_zone(routes: List[Route], baseline_metrics: Dict) -> Dict[int, List[Route]]:
    """Group routes by zone, excluding Old Bhopal wards"""
    zone_routes = {zone_id: [] for zone_id in ZONE_WARDS.keys()}
    
    for route in routes:
        ward_num = get_ward_number(route.ward)
        
        # Skip excluded wards
        if ward_num in EXCLUDED_WARDS:
            continue
        
        # Find which zone this ward belongs to
        for zone_id, wards in ZONE_WARDS.items():
            if ward_num in wards:
                # Add baseline metrics
                if route.route_name in baseline_metrics:
                    route.distance_km = baseline_metrics[route.route_name]['distance_km']
                    route.time_min = baseline_metrics[route.route_name]['time_min']
                zone_routes[zone_id].append(route)
                break
    
    return zone_routes


def optimize_zone(zone_id: int, routes: List[Route]) -> Dict:
    """Optimize routes for a single zone using Google Route Optimization API"""
    print(f"\n🔧 Optimizing Zone {zone_id} (Time-based optimization)...")
    baseline_count = len(routes)
    print(f"   Baseline routes: {baseline_count}")
    
    # Calculate target vehicles (20% reduction)
    target_vehicles = math.ceil(baseline_count * (1 - MAX_VEHICLE_REDUCTION_PCT))
    print(f"   Target vehicles: {target_vehicles} ({baseline_count - target_vehicles} reduction = {MAX_VEHICLE_REDUCTION_PCT*100:.0f}%)")
    
    # Use ALL coordinates (no sampling) to ensure complete coverage
    all_points = get_all_coordinates(routes)
    print(f"   Total collection points: {len(all_points)} (all coordinates)")
    
    # Get start/end points from routes
    route_start_end = []
    for route in routes:
        if route.coordinates:
            route_start_end.append((route.coordinates[0], route.coordinates[-1]))
    
    # Build shipments - one per coordinate point
    points_per_vehicle = math.ceil(len(all_points) / target_vehicles)
    print(f"   Target: ~{points_per_vehicle} points per vehicle")
    
    shipments = []
    for idx, (lat, lon) in enumerate(all_points):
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
                "duration": "10s"  # 10 seconds per stop
            }],
            "loadDemands": {
                "weight": {
                    "amount": "1"
                }
            },
            "label": f"zone{zone_id}_point_{idx}"
        })
    
    # Build vehicles (create target_vehicles with time-based cost)
    vehicles = []
    for idx in range(target_vehicles):
        # Use start/end from corresponding route, or reuse if fewer vehicles than routes
        route_idx = idx % len(route_start_end)
        start, end = route_start_end[route_idx]
        
        vehicles.append({
            "startWaypoint": {
                "location": {
                    "latLng": {
                        "latitude": start[0],
                        "longitude": start[1]
                    }
                }
            },
            "endWaypoint": {
                "location": {
                    "latLng": {
                        "latitude": end[0],
                        "longitude": end[1]
                    }
                }
            },
            "loadLimits": {
                "weight": {
                    "maxLoad": points_per_vehicle + 100  # Large buffer for flexibility
                }
            },
            "costPerHour": COST_PER_HOUR,  # Minimize time
            "costPerKilometer": COST_PER_KM,  # Distance = 0 cost
            "fixedCost": FIXED_COST_PER_VEHICLE,
            "travelMode": "DRIVING",  # Force road-based routing
            # NO time windows - allow unlimited route duration
            "label": f"vehicle_{idx}"
        })
    
    # Build API request with time-based optimization
    request_body = {
        "model": {
            "shipments": shipments,
            "vehicles": vehicles,
            "globalStartTime": "2026-01-06T06:00:00Z",
            "globalEndTime": "2026-01-07T06:00:00Z",  # 24 hour window
            "globalDurationCostPerHour": GLOBAL_DURATION_COST  # Penalize total time
        },
        "searchMode": "RETURN_FAST",
        "populatePolylines": True,
        "timeout": "120s",
        "label": f"zone_{zone_id}_optimization"
    }
    
    # Call Route Optimization API using OAuth2
    # Get credentials from application default
    try:
        credentials, project = google.auth.default(
            scopes=['https://www.googleapis.com/auth/cloud-platform']
        )
        credentials.refresh(Request())
        access_token = credentials.token
    except Exception as e:
        print(f"   ❌ Failed to get OAuth token: {e}")
        print(f"      Please run: gcloud auth application-default login")
        return None
    
    url = "https://routeoptimization.googleapis.com/v1/projects/waste-route-analysis:optimizeTours"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {access_token}"
    }
    
    print(f"   Calling Route Optimization API...")
    response = requests.post(url, headers=headers, json=request_body)
    
    if response.status_code != 200:
        print(f"   ❌ API Error: {response.status_code}")
        print(f"   {response.text}")
        return None
    
    result = response.json()
    print(f"   ✅ Optimization complete")
    
    return result



def generate_kml_from_result(zone_id: int, result: Dict, shipments: list, output_file: str):
    """Generate KML file from optimization result for visualization"""
    print(f"   Generating KML output...")
    
    # Create shipment index to location mapping
    shipment_locations = {}
    for idx, shipment in enumerate(shipments):
        if 'deliveries' in shipment and len(shipment['deliveries']) > 0:
            delivery = shipment['deliveries'][0]
            if 'arrivalWaypoint' in delivery:
                waypoint = delivery['arrivalWaypoint']
                if 'location' in waypoint and 'latLng' in waypoint['location']:
                    shipment_locations[idx] = waypoint['location']['latLng']
    
    # KML header
    kml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <name>Zone {} Optimized Routes</name>
    <Style id="route_style">
        <LineStyle>
            <color>ff0000ff</color>
            <width>3</width>
        </LineStyle>
    </Style>
'''.format(zone_id)
    
    # Extract routes from result
    if 'routes' in result:
        for idx, route in enumerate(result['routes']):
            route_label = route.get('vehicleLabel', f'Route_{idx}')
            
            # Use visits to create path
            coords_list = []
            if 'visits' in route:
                for visit in route['visits']:
                    shipment_idx = visit.get('shipmentIndex', -1)
                    if shipment_idx in shipment_locations:
                        loc = shipment_locations[shipment_idx]
                        lat = loc['latitude']
                        lon = loc['longitude']
                        coords_list.append(f"{lon},{lat},0")
            
            if coords_list:
                # Calculate route stats
                route_distance = sum(
                    t.get('travelDistanceMeters', 0) 
                    for t in route.get('transitions', [])
                ) / 1000
                
                kml_content += f'''
    <Placemark>
        <name>{route_label} ({route_distance:.1f} km, {len(coords_list)} stops)</name>
        <description>Optimized route with {len(coords_list)} collection points</description>
        <styleUrl>#route_style</styleUrl>
        <LineString>
            <coordinates>
                {' '.join(coords_list)}
            </coordinates>
        </LineString>
    </Placemark>
'''
    
    kml_content += '''
</Document>
</kml>
'''
    
    with open(output_file, 'w') as f:
        f.write(kml_content)
    
    print(f"   ✅ KML saved: {output_file}")


def main():
    """Main execution"""
    print("=" * 60)
    print("ROUTE OPTIMIZATION - PHASE 2")
    print("=" * 60)
    
    # Load data
    routes = parse_kml_routes(ROUTES_KML)
    baseline_metrics = load_baseline_metrics(BASELINE_CSV)
    
    # Group by zone
    zone_routes = group_routes_by_zone(routes, baseline_metrics)
    
    # Display zone summary
    print("\n📊 Zone Summary:")
    for zone_id in sorted(zone_routes.keys()):
        route_count = len(zone_routes[zone_id])
        if route_count > 0:
            total_dist = sum(r.distance_km for r in zone_routes[zone_id])
            print(f"   Zone {zone_id:2d}: {route_count:3d} routes, {total_dist:6.1f} km")
    
    # Test Zone 1 only
    print("\n" + "=" * 60)
    print("TESTING ZONE 1 - Zone-wide Consolidation (Max 15% reduction)")
    print("=" * 60)
    
    test_zone = 1
    test_routes = zone_routes[test_zone]
    
    # Baseline metrics
    baseline_distance = sum(r.distance_km for r in test_routes)
    baseline_routes = len(test_routes)
    
    print(f"\n📊 BASELINE:")
    print(f"   Routes: {baseline_routes}")
    print(f"   Distance: {baseline_distance:.2f} km")
    
    # Run optimization
    result = optimize_zone(test_zone, test_routes)
    
    if result:
        # Save JSON result
        json_file = f'zone_{test_zone}_consolidation_test.json'
        with open(json_file, 'w') as f:
            json.dump(result, f, indent=2)
        
        # Generate KML
        all_points = get_all_coordinates(test_routes)
        
        shipments_for_kml = []
        for idx, (lat, lon) in enumerate(all_points):
            shipments_for_kml.append({
                "deliveries": [{
                    "arrivalWaypoint": {
                        "location": {
                            "latLng": {
                                "latitude": lat,
                                "longitude": lon
                            }
                        }
                    }
                }]
            })
        
        kml_file = f'zone_{test_zone}_consolidation_test.kml'
        generate_kml_from_result(test_zone, result, shipments_for_kml, kml_file)
        
        # Extract metrics
        if 'routes' in result:
            routes_with_visits = sum(1 for r in result['routes'] if r.get('visits') and len(r['visits']) > 0)
            opt_distance = sum(
                sum(t.get('travelDistanceMeters', 0) for t in r.get('transitions', []))
                for r in result['routes']
            ) / 1000.0
            
            print(f"\n📊 OPTIMIZED:")
            print(f"   Routes used: {routes_with_visits} (total available: {len(result['routes'])})")
            print(f"   Distance: {opt_distance:.2f} km")
            
            print(f"\n💰 SAVINGS:")
            vehicle_saved = baseline_routes - routes_with_visits
            vehicle_pct = (vehicle_saved / baseline_routes * 100) if baseline_routes > 0 else 0
            dist_saved = baseline_distance - opt_distance
            dist_pct = (dist_saved / baseline_distance * 100) if baseline_distance > 0 else 0
            
            print(f"   Vehicles: {vehicle_saved} saved ({vehicle_pct:.1f}%)")
            print(f"   Distance: {dist_saved:.2f} km saved ({dist_pct:.1f}%)")
            
            # Check if within acceptable range
            if vehicle_pct <= 15:
                print(f"\n   ✅ Vehicle reduction within 15% target")
            else:
                print(f"\n   ⚠️  Vehicle reduction {vehicle_pct:.1f}% exceeds 15% target")
            
            print(f"\n📁 Files:")
            print(f"   • {json_file}")
            print(f"   • {kml_file}")
        else:
            print("\n⚠️  No routes in result")
    else:
        print("\n❌ Optimization failed")


if __name__ == "__main__":
    main()
