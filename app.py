import streamlit as st
from weather_route import predict_route_weather
from streamlit_folium import st_folium

# ---------- PAGE CONFIG ----------
st.set_page_config(
    page_title="Flight Weather Hazard Predictor",
    page_icon="✈️",
    layout="wide"
)

# ---------- CUSTOM CSS ----------
st.markdown("""
    <style>
        .main {
            max-width: 1400px;
            margin-left: auto;
            margin-right: auto;
        }
        .block-container {
            padding-top: 1rem;
            padding-bottom: 1rem;
        }
        .stDownloadButton {
            margin-top: 1rem;
        }
        .header-container {
            display: flex;
            align-items: center;
            gap: 1rem;
        }
        .header-logo img {
            margin-top: -10px;
        }
    </style>
""", unsafe_allow_html=True)

# ---------- HEADER ----------
st.markdown('<div class="header-container">', unsafe_allow_html=True)

col1, col2 = st.columns([1, 8])
with col1:
    st.markdown('<div class="header-logo">', unsafe_allow_html=True)
    st.image("weather.png", width=80)
    st.markdown('</div>', unsafe_allow_html=True)

with col2:
    st.title("Flight Weather Hazard Predictor")
    st.markdown("Predict weather hazards along your flight route using real-time weather data and AI analysis.")

st.markdown('</div>', unsafe_allow_html=True)

# ---------- INPUT FORM ----------
with st.form("route_form"):
    st.subheader("Enter Flight Details")

    cols = st.columns(2)
    with cols[0]:
        st.markdown("**Departure Location**")
        start_lat = st.number_input("Latitude", value=27.1966, key="start_lat")
        start_lon = st.number_input("Longitude", value=77.8812, key="start_lon")

    with cols[1]:
        st.markdown("**Destination Location**")
        end_lat = st.number_input("Latitude", value=28.6746, key="end_lat")
        end_lon = st.number_input("Longitude", value=77.2697, key="end_lon")

    st.markdown("**Flight Time**")
    offset_hours = st.slider(
        "Hours from now for weather prediction",
        0, 120, 6,
        help="Predict weather for X hours in the future"
    )

    submitted = st.form_submit_button("Analyze Route Weather", type="primary")

# ---------- MAIN PROCESS ----------
if submitted:
    with st.spinner("Calculating route and analyzing weather..."):
        try:
            result = predict_route_weather(
                (start_lat, start_lon),
                (end_lat, end_lon),
                offset_hours
            )

            st.info(f"🛰️ The route was interpolated into **{result['interpolation_count']}** segments (~5 km apart) for high-resolution weather checks.")

            with st.expander("📍 View Weather at All Interpolated Points"):
                for i, point in enumerate(result["weather_data_for_points"], 1):
                    coord = point["coord"]
                    weather = point["weather"]
                    st.markdown(f"""
                    **Point {i}**
                    - 📍 Coordinates: **({coord[0]:.4f}, {coord[1]:.4f})**
                    - 🕒 Time: {weather["dt_txt"]}
                    - 🌡️ Temperature: {weather["temp"]}°C
                    - 💨 Wind Speed: {weather["wind_speed"]} m/s
                    - ☁️ Condition: {weather["weather_desc"]}
                    ---""")

            if result["points_with_warnings"]:
                st.subheader("🚨 Weather Hazards Detected")
                for i, warning in enumerate(result["points_with_warnings"], 1):
                    with st.expander(f"**Hazard {i}**: {warning['area']}"):
                        cols = st.columns([1, 1])
                        with cols[0]:
                            st.markdown(f"""
                            **Location**: {warning['area']}  
                            **Coordinates**: {warning['coord']}  
                            **Time**: {warning['weather']['dt_txt']}
                            """)
                        with cols[1]:
                            st.markdown(f"""
                            **Temperature**: {warning['weather']['temp']}°C  
                            **Wind Speed**: {warning['weather']['wind_speed']} m/s  
                            **Conditions**: {warning['weather']['weather_desc']}
                            """)
                        st.markdown("**Hazards Detected**:")
                        for hazard in warning['hazards']:
                            st.markdown(f"- {hazard}")
            else:
                st.success("✅ No significant weather hazards detected along this route.")

            st.subheader("📝 AI-Generated Summary")
            st.markdown(result["summary"])

            st.subheader("Flight Route Weather Map")
            map_col, legend_col = st.columns([5, 2])

            with map_col:
                folium_map = st_folium(
                    result["route_map"],
                    width=1000,
                    height=600,
                    returned_objects=[]
                )

                st.download_button(
                    label="Download Map as HTML",
                    data=result["route_map"]._repr_html_(),
                    file_name="flight_weather_map.html",
                    mime="text/html"
                )

            with legend_col:
                st.markdown("""
                **Map Legend**
                - 🟢 Green: Departure  
                - 🔴 Red: Destination  
                - ⚠️ Orange: Weather Hazard  
                - 🔵 Blue Line: Flight Path  
                """)

        except Exception as e:
            st.error(f"An error occurred: {str(e)}")
            st.error("Please check your coordinates and try again.")

# ---------- SIDEBAR INFO ----------
with st.sidebar:
    st.markdown("""
    ### About This App
    This tool predicts weather hazards along great-circle flight routes using:
    - **OpenWeatherMap API** for weather data  
    - **OpenRouter AI** for hazard summarization  
    - **Geopy** for location information  
    
    The route is calculated at 5km intervals for precision.
    """)

    st.markdown("""
    ### How to Use
    1. Enter departure and destination coordinates  
    2. Set the time offset (when your flight will occur)  
    3. Click "Analyze Route Weather"  
    4. Review hazards on the map and in the report
    """)

    st.markdown("""
    ### Weather Hazard Thresholds
    - High winds: > 15 m/s  
    - Extreme temps: < -40°C or > 45°C  
    - Heavy clouds: > 90% coverage  
    - Storms: Any mention in weather description
    """)
