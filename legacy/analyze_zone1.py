import json
import csv

def analyze_zone1():
    # 1. Calculate Baseline for Zone 1
    baseline_dist = 0.0
    baseline_time = 0.0
    baseline_routes = 0
    
    with open('baseline_route_metrics.csv', 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row['zone_code'] == '1':
                baseline_dist += float(row['distance_km'])
                baseline_time += float(row['time_min'])
                baseline_routes += 1
                
    print(f"BASELINE (Zone 1):")
    print(f"  Routes: {baseline_routes}")
    print(f"  Distance: {baseline_dist:.2f} km")
    print(f"  Time: {baseline_time:.2f} min")

    # 2. Calculate Optimized for Zone 1
    with open('zone_1_optimization_result.json', 'r') as f:
        data = json.load(f)
        
    opt_routes = len(data.get('routes', []))
    opt_dist_meters = 0
    opt_duration_seconds = 0
    
    for route in data.get('routes', []):
        # Distance
        for transition in route.get('transitions', []):
            opt_dist_meters += transition.get('travelDistanceMeters', 0)
            
        # Time (Duration) is a bit trickier, usually end time - start time of route
        # But we can also sum travelDuration + waitDuration + visitDuration
        # Let's use vehicleEndTime - vehicleStartTime if available
        if 'vehicleStartTime' in route and 'vehicleEndTime' in route:
             # parsing ISO strings is annoying without libraries, let's rely on metrics if available or transitions
             pass
        
        # Simpler way from transitions:
        metrics = route.get('metrics', {})
        # Check if metrics exist in root or route?
        # The API v1 usually puts metrics in the response, but let's just sum transitions for now as fallback
    
    # Re-summing duration from transitions is safer
    # But wait, looking at the grep output, transitions have 'totalDuration'.
    # Actually, simpler to just convert meters to km.
    
    opt_dist_km = opt_dist_meters / 1000.0
    
    print(f"\nOPTIMIZED (Zone 1):")
    print(f"  Routes: {opt_routes}")
    print(f"  Distance: {opt_dist_km:.2f} km")
    
    # Savings
    dist_saved = baseline_dist - opt_dist_km
    dist_saved_pct = (dist_saved / baseline_dist) * 100
    routes_saved = baseline_routes - opt_routes
    routes_saved_pct = (routes_saved / baseline_routes) * 100
    
    print(f"\nSAVINGS:")
    print(f"  Distance: {dist_saved:.2f} km ({dist_saved_pct:.1f}%)")
    print(f"  Routes: {routes_saved} ({routes_saved_pct:.1f}%)")

if __name__ == "__main__":
    analyze_zone1()
