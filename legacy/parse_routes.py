#!/usr/bin/env python3
"""
Route Baseline Analysis - Bhopal Municipal Corporation
========================================================
Parses KML route data and computes distance/time metrics using Google Maps API.

Project: Municipal Solid Waste Collection Route Optimization
Phase: 1 - Baseline Establishment
"""

import xml.etree.ElementTree as ET
import requests
import csv
import time
import json
from pathlib import Path
from typing import List, Tuple, Dict, Optional
from dataclasses import dataclass

# Configuration
API_KEY = "AIzaSyAg992i-temaW1puj_KVmOgSrhQh_tDb_M"
KML_FILE = "bmc-routes-all-14092022.kml"
OUTPUT_CSV = "baseline_route_metrics.csv"
MAX_WAYPOINTS = 23  # Google allows 25 total (origin + destination + 23 waypoints)
REQUEST_DELAY = 0.1  # seconds between API calls

# KML namespace
KML_NS = {"kml": "http://www.opengis.net/kml/2.2"}


@dataclass
class Route:
    """Represents a single waste collection route."""
    route_name: str
    vehicle: str
    length_original: float  # Original length from KML (for comparison)
    zone: str
    ward: str
    zone_code: str
    ward_code: str
    coordinates: List[Tuple[float, float]]  # List of (lat, lng) tuples
    
    # Computed metrics
    distance_km: Optional[float] = None
    time_min: Optional[float] = None
    api_status: str = "pending"


def parse_kml(filepath: str) -> List[Route]:
    """Parse KML file and extract all routes with metadata and coordinates."""
    print(f"📂 Parsing KML file: {filepath}")
    
    tree = ET.parse(filepath)
    root = tree.getroot()
    
    routes = []
    
    # Find all Placemark elements
    for placemark in root.iter("{http://www.opengis.net/kml/2.2}Placemark"):
        route = _parse_placemark(placemark)
        if route:
            routes.append(route)
    
    print(f"✅ Found {len(routes)} routes")
    return routes


def _parse_placemark(placemark) -> Optional[Route]:
    """Parse a single Placemark element into a Route object."""
    # Extract metadata from ExtendedData/SchemaData/SimpleData
    metadata = {}
    schema_data = placemark.find(".//{http://www.opengis.net/kml/2.2}SchemaData")
    
    if schema_data is not None:
        for simple_data in schema_data.findall("{http://www.opengis.net/kml/2.2}SimpleData"):
            name = simple_data.get("name")
            value = simple_data.text if simple_data.text else ""
            metadata[name] = value
    
    # Extract coordinates from LineString
    line_string = placemark.find(".//{http://www.opengis.net/kml/2.2}LineString")
    if line_string is None:
        return None
    
    coords_elem = line_string.find("{http://www.opengis.net/kml/2.2}coordinates")
    if coords_elem is None or not coords_elem.text:
        return None
    
    # Parse coordinate string: "lng,lat lng,lat ..."
    coords_text = coords_elem.text.strip()
    coordinates = []
    
    for point in coords_text.split():
        parts = point.split(",")
        if len(parts) >= 2:
            lng = float(parts[0])
            lat = float(parts[1])
            coordinates.append((lat, lng))
    
    if len(coordinates) < 2:
        return None
    
    # Parse original length
    try:
        length_original = float(metadata.get("length", "0"))
    except ValueError:
        length_original = 0.0
    
    return Route(
        route_name=metadata.get("route_name", "Unknown"),
        vehicle=metadata.get("vehicle", ""),
        length_original=length_original,
        zone=metadata.get("zone", ""),
        ward=metadata.get("ward", ""),
        zone_code=metadata.get("zone_code", ""),
        ward_code=metadata.get("ward_code", ""),
        coordinates=coordinates
    )


def sample_waypoints(coordinates: List[Tuple[float, float]], max_points: int = 25) -> List[Tuple[float, float]]:
    """Sample evenly-spaced waypoints from a coordinate list."""
    n = len(coordinates)
    
    if n <= max_points:
        return coordinates
    
    # Sample evenly, always including first and last
    indices = [int(i * (n - 1) / (max_points - 1)) for i in range(max_points)]
    return [coordinates[i] for i in indices]


def get_route_metrics(route: Route) -> Tuple[Optional[float], Optional[float], str]:
    """
    Call Google Maps Directions API to get distance and duration.
    Returns: (distance_km, time_min, status)
    """
    # Sample waypoints
    sampled = sample_waypoints(route.coordinates, MAX_WAYPOINTS + 2)  # +2 for origin/dest
    
    if len(sampled) < 2:
        return None, None, "insufficient_points"
    
    # Build API request
    origin = f"{sampled[0][0]},{sampled[0][1]}"
    destination = f"{sampled[-1][0]},{sampled[-1][1]}"
    
    waypoints = ""
    if len(sampled) > 2:
        wp_list = [f"{lat},{lng}" for lat, lng in sampled[1:-1]]
        waypoints = "|".join(wp_list)
    
    url = "https://maps.googleapis.com/maps/api/directions/json"
    params = {
        "origin": origin,
        "destination": destination,
        "key": API_KEY,
        "mode": "driving",
    }
    
    if waypoints:
        params["waypoints"] = waypoints
    
    try:
        response = requests.get(url, params=params, timeout=30)
        data = response.json()
        
        if data.get("status") != "OK":
            return None, None, data.get("status", "UNKNOWN_ERROR")
        
        # Sum up all legs
        total_distance_m = 0
        total_duration_s = 0
        
        for leg in data["routes"][0]["legs"]:
            total_distance_m += leg["distance"]["value"]
            total_duration_s += leg["duration"]["value"]
        
        distance_km = total_distance_m / 1000.0
        time_min = total_duration_s / 60.0
        
        return distance_km, time_min, "OK"
        
    except requests.exceptions.RequestException as e:
        return None, None, f"REQUEST_ERROR: {str(e)}"
    except (KeyError, IndexError) as e:
        return None, None, f"PARSE_ERROR: {str(e)}"


def process_routes(routes: List[Route], start_idx: int = 0, limit: Optional[int] = None) -> List[Route]:
    """Process routes through Google Maps API."""
    total = len(routes)
    end_idx = min(start_idx + limit, total) if limit else total
    
    print(f"\n🚛 Processing routes {start_idx + 1} to {end_idx} of {total}")
    print("=" * 60)
    
    success_count = 0
    error_count = 0
    
    for i in range(start_idx, end_idx):
        route = routes[i]
        
        # Progress indicator
        progress = (i - start_idx + 1) / (end_idx - start_idx) * 100
        print(f"[{progress:5.1f}%] Processing: {route.route_name[:40]:<40}", end=" ")
        
        # Get metrics from API
        distance, duration, status = get_route_metrics(route)
        
        route.distance_km = distance
        route.time_min = duration
        route.api_status = status
        
        if status == "OK":
            print(f"✅ {distance:.2f} km, {duration:.1f} min")
            success_count += 1
        else:
            print(f"❌ {status}")
            error_count += 1
        
        # Rate limiting
        time.sleep(REQUEST_DELAY)
    
    print("=" * 60)
    print(f"✅ Success: {success_count} | ❌ Errors: {error_count}")
    
    return routes


def save_to_csv(routes: List[Route], filepath: str):
    """Save route metrics to CSV file."""
    print(f"\n💾 Saving to {filepath}")
    
    with open(filepath, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        
        # Header
        writer.writerow([
            'route_name', 'zone', 'ward', 'zone_code', 'ward_code',
            'distance_km', 'time_min', 'original_length_km', 'num_gps_points', 'api_status'
        ])
        
        # Data rows
        for route in routes:
            writer.writerow([
                route.route_name,
                route.zone,
                route.ward,
                route.zone_code,
                route.ward_code,
                f"{route.distance_km:.2f}" if route.distance_km else "",
                f"{route.time_min:.1f}" if route.time_min else "",
                f"{route.length_original:.2f}",
                len(route.coordinates),
                route.api_status
            ])
    
    print(f"✅ Saved {len(routes)} routes to CSV")


def print_summary(routes: List[Route]):
    """Print summary statistics."""
    successful = [r for r in routes if r.api_status == "OK"]
    
    if not successful:
        print("\n⚠️  No successful routes to summarize")
        return
    
    total_distance = sum(r.distance_km for r in successful)
    total_time = sum(r.time_min for r in successful)
    avg_distance = total_distance / len(successful)
    avg_time = total_time / len(successful)
    
    print("\n" + "=" * 60)
    print("📊 SUMMARY STATISTICS")
    print("=" * 60)
    print(f"Total routes processed:  {len(routes)}")
    print(f"Successful API calls:    {len(successful)}")
    print(f"Total distance:          {total_distance:.1f} km")
    print(f"Total estimated time:    {total_time:.1f} min ({total_time/60:.1f} hours)")
    print(f"Average distance/route:  {avg_distance:.2f} km")
    print(f"Average time/route:      {avg_time:.1f} min")
    print("=" * 60)


def main():
    """Main entry point."""
    print("\n" + "=" * 60)
    print("🏛️  BHOPAL MUNICIPAL CORPORATION")
    print("   Waste Collection Route Baseline Analysis")
    print("=" * 60)
    
    # Parse KML
    routes = parse_kml(KML_FILE)
    
    # Process through API
    routes = process_routes(routes)
    
    # Save results
    save_to_csv(routes, OUTPUT_CSV)
    
    # Print summary
    print_summary(routes)
    
    print("\n✅ Analysis complete!")
    print(f"   Results saved to: {OUTPUT_CSV}")
    print(f"   Open report.html for visual summary")


if __name__ == "__main__":
    main()
