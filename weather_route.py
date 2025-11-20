# Import necessary modules
import math
import requests
import time
from datetime import datetime, timedelta
from geopy.distance import geodesic
from geopy.geocoders import Nominatim
from geopy.location import Location
from typing import Optional
from geopy.exc import GeocoderTimedOut, GeocoderUnavailable
import folium

# Constants
GEOCODER = Nominatim(user_agent="weather_route_app")
OPENWEATHER_API_KEY = "3b8cba20bf2ff3c385c72b7a65643965"  # Replace with your actual key
OPENROUTER_API_KEY = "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"    # Replace with your actual key

def interpolate_route(start_coord, end_coord, interval_km=5):
    """Calculate great-circle route points at ~5km intervals."""
    distance = geodesic(start_coord, end_coord).km
    num_points = int(distance / interval_km)
    lat1, lon1 = map(math.radians, start_coord)
    lat2, lon2 = map(math.radians, end_coord)
    points = []

    for i in range(num_points + 1):
        f = i / num_points
        delta = 2 * math.asin(math.sqrt(
            math.sin((lat2 - lat1) / 2)**2 +
            math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2)**2))
        A = math.sin((1 - f) * delta) / math.sin(delta)
        B = math.sin(f * delta) / math.sin(delta)
        x = A * math.cos(lat1) * math.cos(lon1) + B * math.cos(lat2) * math.cos(lon2)
        y = A * math.cos(lat1) * math.sin(lon1) + B * math.cos(lat2) * math.sin(lon2)
        z = A * math.sin(lat1) + B * math.sin(lat2)
        lat = math.atan2(z, math.sqrt(x**2 + y**2))
        lon = math.atan2(y, x)
        points.append((math.degrees(lat), math.degrees(lon)))

    return points

def fetch_weather(lat, lon, time_offset_hours):
    """Fetch weather data from OpenWeather API."""
    future_time = datetime.utcnow() + timedelta(hours=time_offset_hours)
    url = f"https://api.openweathermap.org/data/2.5/forecast?lat={lat}&lon={lon}&appid={OPENWEATHER_API_KEY}&units=metric"
    
    try:
        response = requests.get(url, timeout=10).json()
        
        if 'list' not in response or not isinstance(response['list'], list):
            raise ValueError(f"Unexpected weather response structure: {response}")

        forecast = min(response['list'], key=lambda x: abs(datetime.utcfromtimestamp(x['dt']) - future_time))
        
        return {
            "dt_txt": forecast["dt_txt"],
            "temp": forecast["main"]["temp"],
            "wind_speed": forecast["wind"]["speed"],
            "weather_main": forecast["weather"][0]["main"],
            "weather_desc": forecast["weather"][0]["description"],
            "clouds": forecast["clouds"]["all"]
        }

    except Exception as e:
        print(f"Error fetching weather: {e}")
        return {
            "dt_txt": "N/A",
            "temp": 0,
            "wind_speed": 0,
            "weather_main": "N/A",
            "weather_desc": "Error fetching data",
            "clouds": 0
        }

def detect_hazard(weather):
    """Identify potential weather hazards."""
    hazards = []
    if weather["wind_speed"] > 15:
        hazards.append("Turbulence risk due to high wind speeds")
    if "storm" in weather["weather_desc"].lower():
        hazards.append("Thunderstorm detected")
    if weather["temp"] < -40 or weather["temp"] > 45:
        hazards.append("Extreme temperature")
    if weather["clouds"] > 90:
        hazards.append("Low visibility due to heavy clouds")
    return hazards

def get_area_name(lat: float, lon: float, retries: int = 3) -> str:
    """Get geographic name from coordinates."""
    for attempt in range(retries):
        try:
            location: Optional[Location] = GEOCODER.reverse(  # type: ignore[call-overload]
                (lat, lon),
                exactly_one=True,
                language="en"  # type: ignore[arg-type]
            )
            if location:
                return location.address
            return "Unknown Area"
        except (GeocoderTimedOut, GeocoderUnavailable):
            time.sleep(2)
    return "Unknown Area"

import requests

def summarize_warnings(warnings_list):
    """Generate summary using OpenRouter API."""
    prompt = "Summarize the following flight weather hazards:\n\n"
    for i, warn in enumerate(warnings_list):
        prompt += f"{i+1}. Location: {warn['area']}, Coordinates: {warn['coord']}, Hazards: {', '.join(warn['hazards'])}\n"
    prompt += "\nProvide a clear and concise warning summary."

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }

    body = {
        "model": "mistralai/mixtral-8x7b-instruct",  # You can change to any other model here
        "messages": [
            {"role": "user", "content": prompt}
        ]
    }

    try:
        response = requests.post("https://openrouter.ai/api/v1/chat/completions", 
                                 headers=headers, json=body, timeout=20)
        response.raise_for_status()
        return response.json()['choices'][0]['message']['content']
    except requests.exceptions.Timeout:
        return "The request to OpenRouter timed out. Please try again."
    except requests.exceptions.RequestException as e:
        return f"An error occurred while summarizing warnings: {str(e)}"

    
def create_route_map(route, warnings):
    """Create interactive Folium map with route and warnings."""
    # Calculate map center
    mid_lat = sum(p[0] for p in route) / len(route)
    mid_lon = sum(p[1] for p in route) / len(route)
    
    m = folium.Map(location=[mid_lat, mid_lon], zoom_start=4, tiles='cartodbpositron')
    
    # Add route line
    folium.PolyLine(
        locations=route,
        color='#1f77b4',
        weight=3,
        opacity=0.8,
        tooltip="Flight Path"
    ).add_to(m)
    
    # Add start and end markers
    folium.Marker(
        location=route[0],
        popup=f"<b>Departure:</b> {get_area_name(*route[0])}",
        icon=folium.Icon(color='green', icon='plane', prefix='fa')
    ).add_to(m)
    
    folium.Marker(
        location=route[-1],
        popup=f"<b>Destination:</b> {get_area_name(*route[-1])}",
        icon=folium.Icon(color='red', icon='plane', prefix='fa')
    ).add_to(m)
    
    # Add warning markers with custom icons
    hazard_icon = folium.Icon(color='orange', icon='exclamation-triangle', prefix='fa')
    
    for warning in warnings:
        folium.Marker(
            location=warning['coord'],
            popup=folium.Popup(
                f"""
                <b>Location:</b> {warning['area']}<br>
                <b>Coordinates:</b> {warning['coord']}<br>
                <b>Hazards:</b> {', '.join(warning['hazards'])}<br>
                <b>Temperature:</b> {warning['weather']['temp']}°C<br>
                <b>Wind Speed:</b> {warning['weather']['wind_speed']} m/s<br>
                <b>Conditions:</b> {warning['weather']['weather_desc']}
                """,
                max_width=300
            ),
            icon=hazard_icon,
            tooltip="Weather Hazard"
        ).add_to(m)
    
    return m

def predict_route_weather(start_coord, end_coord, time_offset_hours):
    """Main function to predict weather along route with interpolation info."""
    route = interpolate_route(start_coord, end_coord)
    interpolation_count = len(route)
    warnings = []
    weather_data_for_points = []

    for lat, lon in route:
        weather = fetch_weather(lat, lon, time_offset_hours)

        # Save weather data for all points
        weather_data_for_points.append({
            "coord": (lat, lon),
            "weather": {
                "dt_txt": weather["dt_txt"],
                "temp": weather["temp"],
                "wind_speed": weather["wind_speed"],
                "weather_main": weather["weather_main"],
                "weather_desc": weather["weather_desc"],
                "clouds": weather["clouds"]
            }
        })

        # Check if there are any hazards
        hazards = detect_hazard(weather)
        if hazards:
            area = get_area_name(lat, lon)
            warnings.append({
                "coord": (lat, lon),
                "area": area,
                "hazards": hazards,
                "weather": weather
            })

    # Generate AI summary
    summary = summarize_warnings(warnings)

    # Create interactive map
    route_map = create_route_map(route, warnings)

    return {
        "route": route,
        "points_with_warnings": warnings,
        "summary": summary,
        "route_map": route_map,
        "weather_data_for_points": weather_data_for_points,
        "interpolation_count": interpolation_count
    }
