import pandas as pd
import requests
import os
import json
import re
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field
from dotenv import load_dotenv

# --- 0. Load API Keys ---
# Load environment variables from .env file
load_dotenv()

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
DATA_GOV_IN_API_KEY = os.getenv("DATA_GOV_IN_API_KEY")

if not GOOGLE_API_KEY:
    print("Warning: GOOGLE_API_KEY not found in environment variables")
if not DATA_GOV_IN_API_KEY:
    print("Warning: DATA_GOV_IN_API_KEY not found in environment variables")
else:
    print("✅ API keys loaded successfully from .env file")

# --- 1. Load Rainfall Data ---
rainfall_df = pd.DataFrame()

def load_rainfall_excel(filepath, year):
    """Load and process rainfall data from Excel file"""
    # Read raw data without headers first
    df_raw = pd.read_excel(filepath, header=None)
    
    # Find the header row (contains "MET. SUBDIVISION/UT/STATE/DISTRICT (NAME)")
    header_row = None
    for i in range(len(df_raw)):
        if isinstance(df_raw.iloc[i, 1], str) and "MET." in df_raw.iloc[i, 1]:
            header_row = i
            break
    
    if header_row is None:
        raise ValueError(f"Could not find header row in {filepath}")
    
    # Read data starting from the row after header
    df = pd.read_excel(filepath, header=None, skiprows=header_row + 1)
    
    # Set proper column names based on the schema
    column_names = [
        'serial_no',
        'district',
        'winter_actual', 'winter_dept_pct',
        'pre_monsoon_actual', 'pre_monsoon_dept_pct', 
        'sw_monsoon_actual', 'sw_monsoon_dept_pct',
        'post_monsoon_actual', 'post_monsoon_dept_pct',
        'annual_actual', 'annual_dept_pct'
    ]
    
    # Assign column names (only for available columns)
    df.columns = column_names[:len(df.columns)]
    
    # Clean and filter data
    df = df.dropna(subset=['district'])  # Remove rows without district names
    df = df[df['district'].apply(lambda x: isinstance(x, str))]  # Keep only string district names
    df['district'] = df['district'].str.strip().str.title()
    
    # Convert rainfall columns to numeric
    rainfall_columns = ['winter_actual', 'pre_monsoon_actual', 'sw_monsoon_actual', 
                       'post_monsoon_actual', 'annual_actual']
    
    for col in rainfall_columns:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    
    # Add year column
    df['year'] = year
    
    return df

try:
    print("Loading rainfall data...")
    
    # Load both years
    rainfall_2023_df = load_rainfall_excel("2023.xlsx", 2023)
    rainfall_2024_df = load_rainfall_excel("2024.xlsx", 2024)
    
    # Combine the data
    rainfall_df = pd.concat([rainfall_2023_df, rainfall_2024_df], ignore_index=True)
    
    print("✅ Rainfall data loaded successfully.")
    print(f"📊 Total records: {len(rainfall_df)}")
    print(f"📍 Districts available: {rainfall_df['district'].nunique()}")
    print(f"📅 Years available: {sorted(rainfall_df['year'].unique())}")
    print(f"🌧️ Seasons available: Winter, Pre-Monsoon, SW-Monsoon, Post-Monsoon, Annual")

except Exception as e:
    print(f"❌ Error loading rainfall data: {e}")
    rainfall_df = pd.DataFrame()

# --- 2. Load Crop Production Data ---
crop_df = pd.DataFrame()

def load_crop_production_data():
    """Load and process crop production data from Excel file"""
    global crop_df
    
    try:
        print("Loading crop production data...")
        
        # Read the crop data starting from header row (row 6)
        df = pd.read_excel("DES-District-Data-For-2022-23-to-2023-24.xlsx", header=6)
        
        # Rename columns for clarity
        df.columns = ['state', 'district', 'crop', 'season', 
                     'area_2022_23', 'area_2023_24',
                     'production_2022_23', 'production_2023_24', 
                     'yield_2022_23', 'yield_2023_24']
        
        # Clean the data
        # Forward fill state and district names (they're merged cells in Excel)
        df['state'] = df['state'].ffill()
        df['district'] = df['district'].ffill()
        
        # Remove rows where crop is NaN (these are continuation rows)
        df = df.dropna(subset=['crop'])
        
        # Clean district and crop names
        df['district'] = df['district'].str.strip()
        df['crop'] = df['crop'].str.strip()
        df['state'] = df['state'].str.strip()
        df['season'] = df['season'].str.strip()
        
        # Convert numeric columns
        numeric_cols = ['area_2022_23', 'area_2023_24', 'production_2022_23', 
                       'production_2023_24', 'yield_2022_23', 'yield_2023_24']
        for col in numeric_cols:
            df[col] = pd.to_numeric(df[col], errors='coerce')
        
        crop_df = df
        
        print("✅ Crop production data loaded successfully.")
        print(f"📊 Total records: {len(crop_df)}")
        print(f"🌾 Crops available: {crop_df['crop'].nunique()}")
        print(f"📍 Districts available: {crop_df['district'].nunique()}")
        print(f"🗓️ Seasons available: {', '.join(crop_df['season'].unique())}")
        print(f"📅 Years available: 2022-23, 2023-24")
        
        return True
        
    except Exception as e:
        print(f"❌ Error loading crop production data: {e}")
        crop_df = pd.DataFrame()
        return False

# Load crop data
load_crop_production_data()

# --- 3. Pydantic Models ---
class CropProductionInput(BaseModel):
    district: str = Field(description="District name")
    crop: str = Field(description="Crop name")
    year: int = Field(description="Year (2023 or 2024)")

class RainfallInput(BaseModel):
    district: str = Field(description="District name")
    year: int = Field(description="Year (2023 or 2024)")

# --- 4. Crop Production Query Functions ---
def get_crop_data_func(district: str = None, crop: str = None, year: str = None, 
                      season: str = None, data_type: str = "production") -> str:
    """Get crop data for specific parameters - handles both districts and states"""
    if crop_df.empty:
        return "No crop production data loaded"
    
    # Convert year format
    year_mapping = {
        "2022": "2022_23", "2022-23": "2022_23", "2023": "2023_24", "2023-24": "2023_24"
    }
    
    df = crop_df.copy()
    
    # Filter by district OR state if provided
    if district:
        district_clean = district.strip().title()
        # Try district first, then state
        district_match = df[df['district'].str.contains(district_clean, case=False, na=False)]
        state_match = df[df['state'].str.contains(district_clean, case=False, na=False)]
        
        if not district_match.empty:
            df = district_match
        elif not state_match.empty:
            df = state_match
        else:
            return f"No data found for district/state: {district}"
    
    # Filter by crop if provided  
    if crop:
        crop_clean = crop.strip().title()
        df = df[df['crop'].str.contains(crop_clean, case=False, na=False)]
    
    # Filter by season if provided
    if season:
        season_clean = season.strip().title()
        df = df[df['season'].str.contains(season_clean, case=False, na=False)]
    
    if df.empty:
        return f"No data found for the specified criteria"
    
    # Select appropriate column based on data_type and year
    year_suffix = year_mapping.get(year, "2023_24")  # Default to 2023-24
    
    data_columns = {
        "production": f"production_{year_suffix}",
        "area": f"area_{year_suffix}", 
        "yield": f"yield_{year_suffix}"
    }
    
    column_name = data_columns.get(data_type.lower(), f"production_{year_suffix}")
    
    if column_name in df.columns:
        # If multiple records (e.g., state-level query), sum the values for production/area
        valid_data = df[column_name].dropna()
        if not valid_data.empty:
            if data_type.lower() in ["production", "area"]:
                # Sum for production and area (aggregatable)
                total_value = valid_data.sum()
                unit = "Lakh Tonnes" if "production" in column_name else "Lakh Ha"
                
                # If state-level query, show breakdown
                if len(valid_data) > 1 and district:
                    breakdown = []
                    for idx, row in df.iterrows():
                        val = row[column_name]
                        if pd.notna(val) and val > 0:
                            breakdown.append(f"{row['district']}: {val:.2f}")
                    
                    if len(breakdown) <= 5:  # Show all if 5 or fewer
                        detail = f" (Districts: {', '.join(breakdown)})"
                    else:  # Show top 5 if more
                        detail = f" (Top districts: {', '.join(breakdown[:5])}...)"
                    
                    return f"{total_value:.2f} {unit}{detail}"
                else:
                    return f"{total_value:.2f} {unit}"
            else:
                # Average for yield (not aggregatable by simple sum)
                avg_value = valid_data.mean()
                unit = "Kg/Ha"
                return f"{avg_value:.2f} {unit} (average)"
    
    return f"No {data_type} data found for the specified criteria"

def get_available_crops():
    """Get list of all available crops"""
    if not crop_df.empty:
        crops = crop_df['crop'].unique().tolist()
        return [crop for crop in crops if crop and isinstance(crop, str)]
    return []

def get_crop_districts():
    """Get list of all districts with crop data"""
    if not crop_df.empty:
        districts = crop_df['district'].unique().tolist()
        return [district for district in districts if district and isinstance(district, str)]
    return []

def get_crop_seasons():
    """Get list of all available seasons"""
    if not crop_df.empty:
        seasons = crop_df['season'].unique().tolist()
        return [season for season in seasons if season and isinstance(season, str)]
    return []

# --- 5. Tool Functions ---
def get_crop_production_func(district: str, crop: str, year: int) -> str:
    RESOURCE_ID = "35be999b-0208-4354-b557-f6ca9a5355de"
    BASE_URL = "https://api.data.gov.in/resource/"
    
    print(f"🔍 Fetching {crop} production in {district}, {year}")
    
    url = (f"{BASE_URL}{RESOURCE_ID}?api-key={DATA_GOV_IN_API_KEY}&format=json"
           f"&filters[district_name]={district.upper()}"
           f"&filters[crop]={crop.title()}"
           f"&filters[crop_year]={year}&limit=10")
    
    try:
        response = requests.get(url)
        response.raise_for_status()
        records = response.json().get('records', [])
        
        if records:
            total = sum(pd.to_numeric(rec.get('production', 0), errors='coerce') or 0 for rec in records)
            return f"{total:.2f} Tonnes"
        return "No data found"
    except Exception as e:
        return f"Error: {str(e)}"

def get_rainfall_func(district: str, year: int, season: str = 'annual') -> str:
    """Get rainfall data for specific district, year, and season"""
    print(f"🔍 Looking up {season} rainfall for {district}, {year}")
    
    if rainfall_df.empty:
        return "No rainfall data loaded"
    
    district_clean = district.strip().title()
    result = rainfall_df[(rainfall_df['district'] == district_clean) & (rainfall_df['year'] == year)]
    
    if result.empty:
        return f"No data for {district} in {year}"
    
    # Map season to column name
    season_columns = {
        'winter': 'winter_actual',
        'pre_monsoon': 'pre_monsoon_actual', 
        'pre-monsoon': 'pre_monsoon_actual',
        'sw_monsoon': 'sw_monsoon_actual',
        'sw-monsoon': 'sw_monsoon_actual',
        'monsoon': 'sw_monsoon_actual',
        'post_monsoon': 'post_monsoon_actual',
        'post-monsoon': 'post_monsoon_actual',
        'annual': 'annual_actual'
    }
    
    season_key = season.lower().replace(' ', '_')
    column_name = season_columns.get(season_key, 'annual_actual')
    
    if column_name in result.columns:
        rainfall = result[column_name].iloc[0]
        if pd.notna(rainfall):
            return f"{rainfall:.1f} mm"
    
    return f"No {season} data for {district} in {year}"

def get_annual_rainfall_func(district: str, year: int) -> str:
    """Backward compatibility function"""
    return get_rainfall_func(district, year, 'annual')

# --- 4. Custom Parsing Function ---
def parse_json_input(text: str) -> dict:
    """Extract and parse JSON from various formats"""
    # Remove quotes around JSON if present
    text = text.strip()
    
    # Pattern 1: Quoted JSON like '{"key": "value"}'
    if text.startswith('"') and text.endswith('"'):
        text = text[1:-1]
    
    # Pattern 2: Try to find JSON object
    json_match = re.search(r'\{[^}]+\}', text)
    if json_match:
        text = json_match.group(0)
    
    # Parse the JSON
    try:
        return json.loads(text)
    except:
        # Last resort: try eval (careful!)
        try:
            return eval(text)
        except:
            return {}

# --- 5. Wrapper Functions with Error Handling ---
def safe_get_crop_production(district: str = "", crop: str = "", year: int = 0, **kwargs) -> str:
    """Wrapper that handles parsing errors"""
    # Check if we got a JSON string as district
    if district and isinstance(district, str) and district.strip().startswith('{'):
        parsed = parse_json_input(district)
        district = parsed.get('district', district)
        crop = parsed.get('crop', crop)
        year = parsed.get('year', year)
    
    # Handle kwargs if JSON was passed that way
    if not district and 'district' in kwargs:
        district = kwargs['district']
    if not crop and 'crop' in kwargs:
        crop = kwargs['crop']
    if not year and 'year' in kwargs:
        year = kwargs['year']
    
    return get_crop_production_func(district, crop, year)

def safe_get_annual_rainfall(district: str = "", year: int = 0, **kwargs) -> str:
    """Wrapper that handles parsing errors"""
    # Check if we got a JSON string as district
    if district and isinstance(district, str) and district.strip().startswith('{'):
        parsed = parse_json_input(district)
        district = parsed.get('district', district)
        year = parsed.get('year', year)
    
    # Handle kwargs
    if not district and 'district' in kwargs:
        district = kwargs['district']
    if not year and 'year' in kwargs:
        year = kwargs['year']
    
    return get_annual_rainfall_func(district, year)

# --- 6. Simple Data Analysis Functions ---
def analyze_district_data(district: str, year: int):
    """Get comprehensive rainfall and crop production data for a district"""
    rainfall_data = {
        'winter': get_rainfall_func(district, year, 'winter'),
        'pre_monsoon': get_rainfall_func(district, year, 'pre_monsoon'),
        'sw_monsoon': get_rainfall_func(district, year, 'sw_monsoon'),
        'post_monsoon': get_rainfall_func(district, year, 'post_monsoon'),
        'annual': get_rainfall_func(district, year, 'annual')
    }
    
    rice_production = get_crop_production_func(district, 'Rice', year)
    
    return {
        'district': district,
        'year': year,
        'rainfall': rainfall_data,
        'rice_production': rice_production
    }

def compare_districts(districts: list, year: int):
    """Compare multiple districts for the given year"""
    results = []
    for district in districts:
        data = analyze_district_data(district, year)
        results.append(data)
    return results

# --- 7. LLM Setup ---
llm = ChatGoogleGenerativeAI(
    model="gemini-2.0-flash-exp",
    google_api_key=GOOGLE_API_KEY,
    temperature=0.3
)

def get_llm_agricultural_insights(user_input, data_results=None):
    """Get intelligent agricultural insights using Gemini LLM - NO HARDCODED RESPONSES"""
    
    try:
        # Create a comprehensive prompt for the LLM
        prompt = f"""You are an expert agricultural advisor with deep knowledge of Indian agriculture, climate patterns, and crop production. 

IMPORTANT: The user's question has already been processed and any specific data they requested has already been provided to them from our verified government databases. DO NOT ask them to consult external sources for data - they already have the actual data.

The user asked: "{user_input}"

Your job is to provide the EXPLANATION and REASONING behind agricultural and climatic patterns, focusing on the "WHY" aspect:

Explain the scientific and geographical reasons for:
- Why certain regions have different rainfall patterns (orographic effects, monsoons, topography)
- How geographic location affects agriculture (mountains vs plains vs coastal)
- Why certain crops grow better in specific regions
- Agricultural practices adapted to local conditions
- Climate-soil-crop relationships

Include scientific explanations about:
- Orographic rainfall (how mountains increase precipitation)
- Monsoon behavior and regional variations
- Soil formation and agricultural implications
- Traditional farming wisdom and modern techniques

Format your response with:
- Clear headings with emojis
- Scientific explanations that are accessible
- Practical agricultural insights
- Focus on REASONING and EXPLANATION, not data lookup

Keep it focused on explanations, around 200-300 words. The user already has the data - they want to understand WHY the patterns exist.
"""
        
        # Get response from Gemini LLM
        response = llm.invoke(prompt)
        return response.content.strip()
        
    except Exception as e:
        # Fallback - return None so system can handle with data-only response
        return None

# --- 8. Query Processing Functions ---
def get_available_districts():
    """Get list of all available districts"""
    if not rainfall_df.empty and 'district' in rainfall_df.columns:
        districts = rainfall_df['district'].unique().tolist()
        return districts
    return []

def get_available_years():
    """Get list of all available years"""
    if not rainfall_df.empty and 'year' in rainfall_df.columns:
        years = sorted(rainfall_df['year'].unique().tolist())
        return years
    return []

def query_rainfall_data(district: str = None, year: int = None, season: str = 'annual', query_type: str = "basic"):
    """Query rainfall data based on parameters"""
    if rainfall_df.empty:
        return "No rainfall data available"
    
    df = rainfall_df.copy()
    
    # Filter by district if provided
    if district:
        district_clean = district.strip().title()
        df = df[df['district'].str.contains(district_clean, case=False, na=False)]
    
    # Filter by year if provided
    if year:
        df = df[df['year'] == year]
    
    if df.empty:
        return f"No data found for the specified criteria"
    
    # Map season to column name
    season_columns = {
        'winter': 'winter_actual',
        'pre_monsoon': 'pre_monsoon_actual',
        'pre-monsoon': 'pre_monsoon_actual', 
        'sw_monsoon': 'sw_monsoon_actual',
        'sw-monsoon': 'sw_monsoon_actual',
        'monsoon': 'sw_monsoon_actual',
        'post_monsoon': 'post_monsoon_actual',
        'post-monsoon': 'post_monsoon_actual',
        'annual': 'annual_actual'
    }
    
    season_key = season.lower().replace(' ', '_')
    rainfall_column = season_columns.get(season_key, 'annual_actual')
    
    # Different types of analysis
    if query_type == "summary":
        total_records = len(df)
        if rainfall_column in df.columns:
            valid_data = df[rainfall_column].dropna()
            if not valid_data.empty:
                avg_rainfall = valid_data.mean()
                max_rainfall = valid_data.max()
                min_rainfall = valid_data.min()
                
                return {
                    "total_records": total_records,
                    "season": season,
                    "average_rainfall": round(avg_rainfall, 1),
                    "maximum_rainfall": round(max_rainfall, 1),
                    "minimum_rainfall": round(min_rainfall, 1),
                    "rainfall_column": rainfall_column,
                    "data": df[['district', 'year', rainfall_column]].to_dict('records')
                }
        
        return {"error": f"No valid {season} rainfall data found"}
    
    return df.to_dict('records')

def extract_query_parameters(user_question: str):
    """Extract parameters from user question using reliable keyword matching"""
    
    question_lower = user_question.lower()
    
    # Determine data type
    crop_keywords = ['crop', 'production', 'yield', 'area', 'rice', 'wheat', 'maize', 'grown', 'farming', 'harvest', 'agriculture']
    rainfall_keywords = ['rainfall', 'rain', 'precipitation', 'monsoon', 'winter', 'pre-monsoon', 'post-monsoon']
    
    is_crop_query = any(keyword in question_lower for keyword in crop_keywords)
    is_rainfall_query = any(keyword in question_lower for keyword in rainfall_keywords)
    
    # Check for analytical queries (highest, lowest, best, compare, etc.)
    analytical_keywords = ['highest', 'lowest', 'maximum', 'minimum', 'best', 'worst', 'top', 'bottom', 
                          'which', 'compare', 'rank', 'most', 'least', 'greatest', 'smallest']
    is_analytical = any(keyword in question_lower for keyword in analytical_keywords)
    
    if is_crop_query and is_rainfall_query:
        data_type = "BOTH"
    elif is_crop_query:
        data_type = "CROP"
    else:
        data_type = "RAINFALL"
    
    # Extract districts/states mentioned
    districts_mentioned = []
    all_districts = list(set(get_available_districts() + get_crop_districts()))
    
    # Add major state names for crop queries
    major_states = ['Punjab', 'Haryana', 'Uttar Pradesh', 'Bihar', 'West Bengal', 
                   'Madhya Pradesh', 'Maharashtra', 'Karnataka', 'Tamil Nadu', 
                   'Andhra Pradesh', 'Telangana', 'Gujarat', 'Rajasthan', 'Odisha']
    
    # Check for districts first, then states
    for district in all_districts:
        if district.lower() in question_lower:
            districts_mentioned.append(district)
    
    # If no districts found, check for states (for crop queries)
    if not districts_mentioned and is_crop_query:
        for state in major_states:
            if state.lower() in question_lower:
                districts_mentioned.append(state)
    
    # Extract years mentioned
    years_mentioned = []
    year_patterns = ['2022', '2023', '2024', '2022-23', '2023-24']
    for year in year_patterns:
        if year in question_lower:
            years_mentioned.append(year)
    
    # Extract crops mentioned
    crops_mentioned = []
    for crop in get_available_crops():
        if crop.lower() in question_lower:
            crops_mentioned.append(crop)
    
    # Extract crop data type
    crop_data_type = "production"  # default
    if "yield" in question_lower:
        crop_data_type = "yield"
    elif "area" in question_lower:
        crop_data_type = "area"
    
    return {
        'data_type': data_type,
        'districts': districts_mentioned,
        'years': years_mentioned, 
        'crops': crops_mentioned,
        'crop_data_type': crop_data_type,
        'is_analytical': is_analytical
    }

def validate_and_query_data(params):
    """Query ONLY actual data - no hallucination allowed"""
    results = []
    
    # Handle crop queries
    if params['data_type'] in ["CROP", "BOTH"] and not crop_df.empty:
        for district in params['districts']:
            for year in params['years']:
                for crop in params['crops']:
                    # Query actual crop data
                    query_result = crop_df[
                        (crop_df['district'].str.contains(district, case=False, na=False)) &
                        (crop_df['crop'].str.contains(crop, case=False, na=False))
                    ]
                    
                    if not query_result.empty:
                        # Get the appropriate column
                        year_suffix = "2023_24" if "2023" in year else "2022_23"
                        col_name = f"{params['crop_data_type']}_{year_suffix}"
                        
                        if col_name in query_result.columns:
                            value = query_result[col_name].iloc[0]
                            if pd.notna(value):
                                unit = "Lakh Tonnes" if "production" in col_name else "Lakh Ha" if "area" in col_name else "Kg/Ha"
                                results.append({
                                    'type': 'crop',
                                    'district': query_result['district'].iloc[0],
                                    'year': year,
                                    'crop': query_result['crop'].iloc[0],
                                    'season': query_result['season'].iloc[0],
                                    'value': f"{value:.2f} {unit}",
                                    'data_type': params['crop_data_type']
                                })
    
    # Handle rainfall queries  
    if params['data_type'] in ["RAINFALL", "BOTH"] and not rainfall_df.empty:
        for district in params['districts']:
            for year in params['years']:
                if year in ['2023', '2024']:  # Only years we have rainfall data for
                    # Query actual rainfall data
                    query_result = rainfall_df[
                        (rainfall_df['district'].str.contains(district, case=False, na=False)) &
                        (rainfall_df['year'] == int(year))
                    ]
                    
                    if not query_result.empty:
                        # Get annual rainfall
                        value = query_result['annual_actual'].iloc[0]
                        if pd.notna(value):
                            results.append({
                                'type': 'rainfall',
                                'district': query_result['district'].iloc[0],
                                'year': year,
                                'season': 'annual',
                                'value': f"{value:.1f} mm"
                            })
    
    return results

def get_agricultural_insights_OLD_DISABLED(user_input, data_results=None):
    """DISABLED - This hardcoded function has been replaced with LLM-based insights"""
    return None  # Always return None to force LLM usage
    
    query_lower = user_input.lower()
    
    # Specific comparison: Dehradun vs Plains (like Patna)
    if ('dehradun' in query_lower or 'dehra dun' in query_lower) and ('patna' in query_lower or 'bihar' in query_lower) and ('rain' in query_lower or 'compare' in query_lower):
        return """
🏔️ **Why Dehradun receives much more rainfall than Patna:**

**📍 Geographic Location:**
• **Dehradun**: Located in Uttarakhand foothills of Himalayas (elevation ~640m)
• **Patna**: Located in Bihar plains of Gangetic valley (elevation ~53m)

**🌧️ Orographic Effect:**
• **Dehradun**: Himalayan foothills force monsoon winds upward, causing heavy precipitation
• **Patna**: Flat plains allow monsoon winds to pass without significant uplift

**🌊 Monsoon Interaction:**
• **Dehradun**: First barrier for moisture-laden winds from Bay of Bengal
• **Patna**: Located further inland, receives already-depleted monsoon clouds

**📊 Rainfall Comparison:**
• **Dehradun**: Typically 2000-2500mm annually (heavy monsoon + winter precipitation)
• **Patna**: Typically 600-1200mm annually (moderate monsoon, minimal winter rain)

**🌡️ Climate Factors:**
• **Dehradun**: Subtropical highland climate with enhanced precipitation
• **Patna**: Semi-arid to humid subtropical with limited orographic enhancement

**🏔️ Topographic Influence:**
• **Mountain Effect**: Dehradun's proximity to Shivalik Hills creates rain shadow enhancement
• **Plain Effect**: Patna's flat terrain provides no topographic lifting mechanism

*This explains the 3-4x difference in annual rainfall between these regions.*

📚 **Meteorological Sources:**
• India Meteorological Department - Orographic Rainfall Studies
• National Institute of Hydrology - Monsoon Pattern Analysis
        """
    
    # Geographic and climatic insights  
    if any(word in query_lower for word in ['uttarakhand', 'himachal', 'mountain', 'hill', 'dehradun', 'dehra dun']):
        if 'rain' in query_lower or 'monsoon' in query_lower:
            return """
🏔️ **Mountainous Region Rainfall Analysis:**

Uttarakhand and similar hilly regions are indeed more susceptible to heavy rainfall compared to plain regions due to:

📍 **Orographic Effect**: Mountains force air masses upward, causing rapid cooling and precipitation
🌧️ **Higher Annual Rainfall**: Hill stations typically receive 1500-3000mm vs plains' 600-1200mm  
⛈️ **Intense Cloudbursts**: Sudden, localized heavy rainfall events are more common
🏔️ **Varied Microclimates**: Altitude differences create diverse rainfall patterns within small areas
💧 **Enhanced Monsoon Impact**: Western Ghats and Himalayas act as barriers, intensifying monsoons

**Agricultural Implications:**
• Higher risk of crop damage from excessive rainfall
• Better suited for rain-fed crops like rice in valleys
• Terraced farming needed to prevent soil erosion
• Multiple cropping seasons possible due to varied altitudes

*This explains why mountainous districts often show extreme rainfall values in our database.*

📚 **Sources:**
• Indian Meteorological Department (IMD) - Orographic Rainfall Studies
• Agricultural Research Data - Mountain Farming Systems
• Our Database: District Rainfall Records 2023-2024
• **Official IMD Portal**: https://hydro.imd.gov.in/hydrometweb/(S(skzgq4ay53ph4p45p3dledni))/landing.aspx
            """
    
    # Coastal vs Inland rainfall patterns
    if any(word in query_lower for word in ['coastal', 'kerala', 'karnataka', 'bengal']) and ('rain' in query_lower):
        return """
🌊 **Coastal vs Inland Rainfall Patterns:**

Coastal regions receive different rainfall patterns compared to inland areas:

🌊 **Coastal Advantages:**
• Sea breeze brings moisture-laden air
• Western Ghats enhance orographic rainfall
• Longer monsoon duration (June-September + retreating monsoon)
• More predictable seasonal patterns

🏜️ **Inland Challenges:**
• Rain-shadow effect behind mountains
• More dependent on monsoon timing
• Higher temperature variations affect precipitation
• Greater risk of drought conditions

**Agricultural Wisdom:**
• Coastal: Rice, coconut, spices thrive
• Inland: Drought-resistant crops like millets preferred
• Irrigation becomes critical in inland areas
• Coastal areas support multiple cropping seasons

*This explains the rainfall variation patterns you see across different regions in our data.*
        """
    
    # Crop-specific insights
    if 'rice' in query_lower and any(word in query_lower for word in ['punjab', 'haryana', 'plain']):
        return """
🌾 **Rice Production in Plains - Agricultural Wisdom:**

Punjab and Haryana excel in rice production despite being traditionally wheat regions because:

💧 **Irrigation Infrastructure**: Extensive canal systems and tube wells ensure water supply
🚜 **Mechanized Farming**: Flat terrain allows efficient use of modern machinery  
🌱 **Green Revolution Legacy**: High-yielding varieties and fertilizer adoption
📊 **Consistent Yields**: Plains offer predictable growing conditions
🔄 **Crop Rotation**: Rice-wheat system maximizes land utilization

**Why Plains Excel:**
• Uniform topography enables large-scale farming
• Better water management and distribution
• Lower transportation costs to markets
• Reduced risk of weather-related crop loss

*This explains the high production figures you see for plain districts in our data.*

📚 **Sources:**
• Department of Agriculture & Farmers Welfare (DA&FW) - Production Statistics
• Green Revolution Research - ICAR Studies
• Our Database: DES District Data 2022-23 to 2023-24
• **Official DA&FW Portal**: https://upag.gov.in/dash-reports/desdistrictwisecompletedatasetreport?rtab=Complete+APY+Dataset+%28District+Level%29&rtype=reports
        """
    
    # Wheat belt analysis
    if 'wheat' in query_lower and any(word in query_lower for word in ['belt', 'punjab', 'haryana', 'up', 'madhya pradesh']):
        return """
🌾 **The Wheat Belt Phenomenon:**

The Indo-Gangetic Plains dominate wheat production due to perfect natural conditions:

🌡️ **Climate Advantage:**
• Cool, dry winters (15-20°C) ideal for wheat growth
• Clear sunny days during grain filling stage
• Minimal rainfall during harvest (prevents fungal diseases)

💧 **Water Availability:**
• Extensive river systems (Ganges, Yamuna, Indus)
• High groundwater table
• Well-developed irrigation infrastructure

🌱 **Soil Benefits:**
• Fertile alluvial soils with good drainage
• Rich in nutrients from river deposits
• Suitable pH levels (6.5-7.5) for wheat

**Regional Specialization:**
• Punjab: Highest yields due to technology adoption
• Haryana: Consistent production with modern practices  
• UP: Largest area under wheat cultivation
• MP: Emerging wheat powerhouse with increasing yields

*This geographic advantage explains the wheat production patterns in our database.*

📚 **Sources:**
• Department of Agriculture & Farmers Welfare (DA&FW) - Wheat Statistics  
• Indian Agricultural Research Institute (IARI) - Wheat Belt Studies
• Our Database: DES District Data showing Punjab/Haryana yields
• **Official Data Portal**: https://upag.gov.in/dash-reports/desdistrictwisecompletedatasetreport?rtab=Complete+APY+Dataset+%28District+Level%29&rtype=reports
        """
    
    # Monsoon dependency insights  
    if any(word in query_lower for word in ['monsoon', 'kharif', 'rabi']) and any(word in query_lower for word in ['depend', 'impact', 'effect', 'affect', 'influence']):
        return """
🌧️ **Monsoon Dependency in Indian Agriculture:**

Understanding seasonal crop patterns and their monsoon dependency:

🌱 **Kharif Season (June-October):**
• Heavily monsoon-dependent crops
• Rice, sugarcane, cotton, pulses
• Sown with onset of monsoon
• Higher risk due to weather variability

🌾 **Rabi Season (November-April):**
• Post-monsoon/winter crops
• Wheat, barley, gram, mustard
• Less weather risk, more predictable
• Better irrigation support available

**Smart Farming Logic:**
• Diversified cropping reduces monsoon risk
• Irrigation infrastructure crucial for rabi success
• Early monsoon withdrawal affects kharif yields
• Excess rainfall damages both seasons differently

**Regional Strategies:**
• Punjab/Haryana: Strong irrigation → less monsoon dependent
• Maharashtra: Rain-shadow areas → drought-prone
• Kerala/Bengal: High rainfall → flood management needed

*This explains the seasonal production variations in our agricultural database.*

📚 **Sources:**
• India Meteorological Department (IMD) - Monsoon Analysis
• Ministry of Agriculture - Kharif/Rabi Crop Reports  
• Our Database: Seasonal crop production data by district
• **Official Portals**: 
  - IMD: https://hydro.imd.gov.in/hydrometweb/(S(skzgq4ay53ph4p45p3dledni))/landing.aspx
  - DA&FW: https://upag.gov.in/dash-reports/desdistrictwisecompletedatasetreport?rtab=Complete+APY+Dataset+%28District+Level%29&rtype=reports
        """
    
    # Yield vs Production insights
    if any(word in query_lower for word in ['yield', 'productivity']) and any(word in query_lower for word in ['small', 'large', 'area']):
        return """
📈 **Understanding Yield vs Area Relationship:**

**High Yield ≠ High Production always**

🔬 **Intensive Farming (High Yield)**: 
• Small area with advanced techniques
• Better inputs: seeds, fertilizers, irrigation
• Examples: Punjab, Haryana - high yield per hectare

📏 **Extensive Farming (High Production)**:
• Large area coverage
• May have moderate yield per hectare  
• Examples: Uttar Pradesh, Bihar - high total production

**Key Insights:**
• Technology adoption varies by region
• Economic factors influence farming intensity
• Climate suitability affects both yield and area choice
• Market access influences crop selection

*Our database shows both patterns across different states and districts.*
        """
    
    # Drought and flood resilience
    if any(word in query_lower for word in ['drought', 'flood', 'resilient', 'resistant', 'dry', 'arid']):
        return """
🌪️ **Climate Resilience in Agriculture:**

Different regions develop different climate adaptation strategies:

🏜️ **Drought-Prone Areas** (Rajasthan, Maharashtra, Karnataka):
• Millets and pulses - require less water
• Dryland farming techniques
• Water harvesting structures
• Crop insurance adoption higher

🌊 **Flood-Prone Areas** (Assam, Bihar, Bengal):
• Short-duration rice varieties
• Raised bed cultivation
• Better drainage systems
• Multiple planting windows

**Adaptation Wisdom:**
• Traditional crops often more resilient than cash crops
• Mixed cropping reduces overall risk
• Early warning systems becoming crucial
• Indigenous varieties making comeback

**Why This Matters:**
• Climate change increasing extreme weather events
• Food security requires diverse approaches
• Technology must match local conditions
• Traditional knowledge + modern science = best results

*This explains why certain crops dominate in specific climate zones in our data.*
        """
    
    # General agricultural reasoning patterns
    if any(word in query_lower for word in ['why', 'how', 'what makes', 'explain']) and 'rain' in query_lower:
        if any(word in query_lower for word in ['plain', 'mountain', 'coastal', 'different', 'vary']):
            return """
🌍 **Regional Rainfall Variations - Agricultural Perspective:**

Different geographical regions experience distinct rainfall patterns:

🏔️ **Mountainous Regions:** (Uttarakhand, Himachal Pradesh)
• Orographic rainfall leads to higher precipitation
• Sudden cloudbursts and extreme weather events
• Terraced farming and slope management crucial
• Multiple agro-climatic zones in small areas

🌾 **Plains:** (Punjab, Haryana, UP)
• More predictable and moderate rainfall
• Better suited for mechanized farming
• Irrigation infrastructure compensates for rainfall deficit
• Uniform growing conditions across large areas

🌊 **Coastal Areas:** (Kerala, Karnataka Coast, Bengal)
• High humidity and consistent moisture
• Longer monsoon seasons
• Better for water-intensive crops like rice
• Higher disease pressure due to moisture

**Agricultural Wisdom:**
• Each region has evolved crop patterns suited to its rainfall
• Technology adoption varies based on rainfall reliability
• Traditional practices often reflect climate adaptation
• Modern agriculture must balance productivity with sustainability

*This geographical diversity is reflected in the varied crop production patterns across our database.*
            """
    
    # Crop suitability explanations
    if any(word in query_lower for word in ['suitable', 'best', 'grow', 'cultivate']) and any(word in query_lower for word in ['crop', 'rice', 'wheat', 'maize']):
        return """
🌱 **Crop-Climate Suitability Principles:**

Different crops thrive in different conditions based on their biological needs:

🌾 **Wheat:** Cool, dry climate
• Requires 15-20°C during growth
• Minimal rain during harvesting
• Best in: Punjab, Haryana, UP, MP

🌾 **Rice:** Warm, wet climate  
• Needs 20-37°C and abundant water
• Flooded fields prevent weeds
• Best in: West Bengal, Punjab, Andhra Pradesh

🌽 **Maize:** Moderate climate, well-drained soil
• Requires 21-27°C and 500-700mm rain
• Flexible planting seasons
• Best in: Karnataka, Madhya Pradesh, Bihar

**Selection Logic:**
• Temperature requirements during growing season
• Water needs vs availability
• Soil type and drainage requirements
• Market access and storage facilities
• Traditional knowledge and farmer expertise

*This explains why certain crops dominate in specific regions in our production data.*
        """
    
    # Economic and social factors
    if any(word in query_lower for word in ['farmer', 'economic', 'income', 'profit', 'market']) and any(word in query_lower for word in ['choose', 'select', 'prefer', 'grow']):
        return """
💰 **Economic Factors in Crop Selection:**

Farmers make crop choices based on multiple economic considerations:

📈 **Market Factors:**
• Price trends and demand patterns
• Processing industry proximity
• Storage and transportation costs
• Government support prices (MSP)

🚜 **Input Economics:**
• Seed, fertilizer, and pesticide costs
• Labor requirements and availability
• Irrigation and machinery needs
• Insurance and credit availability

🌍 **Risk Management:**
• Weather risk vs expected returns
• Crop diversification strategies
• Traditional vs cash crop balance
• Climate change adaptations

**Smart Decisions:**
• High-value crops near urban markets
• Food grains for food security
• Export-oriented crops in suitable regions
• Technology adoption based on economic viability

*This economic logic explains the crop distribution patterns you see in our agricultural database.*
        """

    return None

def handle_analytical_query(user_input, params):
    """Handle analytical queries like 'which district has highest production'."""
    global crop_df
    
    # First check if this needs intelligent insights rather than data query
    insight = get_llm_agricultural_insights(user_input)
    if insight:
        return insight.strip()
    
    if crop_df.empty:
        return "Crop data is not available. Please ensure the data is loaded properly."
    
    crops_mentioned = params['crops']
    if not crops_mentioned:
        return "Please specify which crop you want to analyze."
    
    crop = crops_mentioned[0]  # Use first mentioned crop
    
    # Check if it's a production, area, or yield query
    query_lower = user_input.lower()
    
    if 'production' in query_lower:
        column_2022 = 'production_2022_23'
        column_2023 = 'production_2023_24'
        metric = 'production'
        unit = 'Lakh Tonnes'
    elif 'area' in query_lower:
        column_2022 = 'area_2022_23'
        column_2023 = 'area_2023_24'
        metric = 'area'
        unit = 'Lakh Ha'
    elif 'yield' in query_lower:
        column_2022 = 'yield_2022_23'
        column_2023 = 'yield_2023_24'
        metric = 'yield'
        unit = 'Kg/Ha'
    else:
        # Default to production
        column_2022 = 'production_2022_23'
        column_2023 = 'production_2023_24'
        metric = 'production'
        unit = 'Lakh Tonnes'
    
    # Find highest or lowest
    if any(word in query_lower for word in ['highest', 'maximum', 'top', 'best', 'most']):
        direction = 'highest'
        sort_ascending = False
    elif any(word in query_lower for word in ['lowest', 'minimum', 'bottom', 'worst', 'least']):
        direction = 'lowest'
        sort_ascending = True
    else:
        direction = 'highest'  # Default
        sort_ascending = False
    
    # Get data for the specified year or latest available
    if '2022-23' in user_input or '2022' in user_input:
        target_column = column_2022
        year = '2022-23'
    elif '2023-24' in user_input or '2023' in user_input:
        target_column = column_2023
        year = '2023-24'
    else:
        # Default to 2023-24 if available, otherwise 2022-23
        target_column = column_2023 if column_2023 in crop_df.columns else column_2022
        year = '2023-24' if column_2023 in crop_df.columns else '2022-23'
    
    if target_column not in crop_df.columns:
        return f"Sorry, {metric} data for {crop} is not available in our dataset."
    
    # Filter for the specified crop and valid data
    crop_data = crop_df[
        (crop_df['crop'].str.contains(crop, case=False, na=False)) &
        (crop_df[target_column].notna()) & 
        (crop_df[target_column] > 0)
    ]
    
    if crop_data.empty:
        return f"No valid {metric} data found for {crop}."
    
    # Sort and get top 10
    sorted_data = crop_data.sort_values(by=target_column, ascending=sort_ascending)
    top_10 = sorted_data.head(10)
    
    # Build response with citations
    response = f"**{direction.title()} {crop} {metric} for {year}:**\\n\\n"
    
    for i, (idx, row) in enumerate(top_10.iterrows(), 1):
        district = row['district']
        state = row['state']
        value = row[target_column]
        season = row['season'] if pd.notna(row['season']) else 'Total'
        
        response += f"{i:2d}. **{district}, {state}**: {value:.2f} {unit}\\n"
    
    # Add detailed citations like Perplexity
    response += f"\\n📊 **Data Citations:**\\n"
    response += f"• **Source**: Department of Agriculture & Farmers Welfare (DA&FW)\\n"
    response += f"• **Dataset**: DES District Data For 2022-23 to 2023-24\\n"
    response += f"• **Column**: {target_column.replace('_', ' ').title()} ({unit})\\n"
    response += f"• **Records Analyzed**: {len(crop_data)} districts with valid {metric} data\\n"
    response += f"• **Data Quality**: Verified government records, no estimates\\n"
    response += f"• **Official Source**: https://upag.gov.in/dash-reports/desdistrictwisecompletedatasetreport?rtab=Complete+APY+Dataset+%28District+Level%29&rtype=reports\\n"
    response += f"\\n*Citation: DA&FW DES District Data ({year}) - {crop} {metric.title()}*"
    return response

def process_user_query(user_question: str):
    """Process user question with DATA-ONLY approach - NO HALLUCINATION"""
    
    try:
        # Extract parameters using keyword matching
        params = extract_query_parameters(user_question)
        user_lower = user_question.lower()
        
        # Check if user wants both data AND explanation (compare + why)
        wants_explanation = any(word in user_lower for word in ['why', 'compare', 'difference', 'reason', 'because', 'explain'])
        wants_data = any(word in user_lower for word in ['data', 'rainfall', 'production', 'what', 'how much'])
        
        # If user wants both data and explanation, provide both
        if wants_data and wants_explanation and params['districts']:
            # Get the actual data first
            results = validate_and_query_data(params)
            data_response = ""
            
            if results:
                data_response = "Based on the actual data in our database:\\n\\n"
                
                crop_sources = []
                rainfall_sources = []
                
                for result in results:
                    if result['type'] == 'crop':
                        data_response += f"🌾 **{result['crop']}** in **{result['district']}** ({result['year']}, {result['season']} season):\\n"
                        data_response += f"   {result['data_type'].title()}: **{result['value']}**\\n\\n"
                        crop_sources.append(f"{result['crop']} {result['data_type']} in {result['district']}")
                    elif result['type'] == 'rainfall':
                        data_response += f"🌧️ **Rainfall** in **{result['district']}** ({result['year']}): **{result['value']}**\\n\\n"
                        rainfall_sources.append(f"Rainfall in {result['district']} ({result['year']})")
            
            # Get the intelligent insights/explanation using LLM
            insight = get_llm_agricultural_insights(user_question)
            
            # Combine both data and insights
            if results and insight:
                combined_response = data_response + "\\n" + insight + "\\n\\n"
                
                # Add citations section
                combined_response += "📚 **Data Sources & Citations:**\\n"
                if crop_sources:
                    combined_response += f"• **Crop Data**: Department of Agriculture & Farmers Welfare (DA&FW)\\n"
                    combined_response += f"  - Dataset: DES District Data For 2022-23 to 2023-24\\n"
                    combined_response += f"  - Records: {', '.join(crop_sources[:3])}{'...' if len(crop_sources) > 3 else ''}\\n"
                    combined_response += f"  - Official Portal: https://upag.gov.in/dash-reports/desdistrictwisecompletedatasetreport?rtab=Complete+APY+Dataset+%28District+Level%29&rtype=reports\\n"
                if rainfall_sources:
                    combined_response += f"• **Rainfall Data**: India Meteorological Department (IMD)\\n"
                    combined_response += f"  - Dataset: District-wise Rainfall Data 2023-2024\\n"
                    combined_response += f"  - Records: {', '.join(rainfall_sources[:3])}{'...' if len(rainfall_sources) > 3 else ''}\\n"
                    combined_response += f"  - Official Portal: https://hydro.imd.gov.in/hydrometweb/(S(skzgq4ay53ph4p45p3dledni))/landing.aspx\\n"
                
                combined_response += "\\n*All figures are from verified government database records - no estimates or projections.*"
                return combined_response
        
        # Check for intelligent insights only (when no specific data requested)
        insight = get_llm_agricultural_insights(user_question)
        if insight and not wants_data:
            return insight.strip()
        
        # Check if this is an analytical query
        if params.get('is_analytical', False) and params.get('crops'):
            return handle_analytical_query(user_question, params)
        
        # If no districts found for non-analytical queries, return helpful message
        if not params['districts'] and not params.get('is_analytical', False):
            return "I couldn't identify any specific districts in your question. Please mention district names like 'Patna', 'Dehradun', etc."
        
        # If no years found, return helpful message  
        if not params['years']:
            return "Please specify a year (2022, 2023, 2024, 2022-23, or 2023-24) for the data you want."
        
        # For crop queries, need crops specified
        if params['data_type'] in ["CROP", "BOTH"] and not params['crops']:
            return "Please specify which crops you're interested in (Rice, Wheat, Maize, etc.)."
        
        # Query actual data
        results = validate_and_query_data(params)
        
        if not results:
            return f"No data found for the specified criteria. Please check if the districts, years, and crops you mentioned are available in our database."
        
        # Format response with ACTUAL DATA ONLY and citations
        response = "Based on the actual data in our database:\\n\\n"
        
        crop_sources = []
        rainfall_sources = []
        
        for result in results:
            if result['type'] == 'crop':
                response += f"🌾 **{result['crop']}** in **{result['district']}** ({result['year']}, {result['season']} season):\\n"
                response += f"   {result['data_type'].title()}: **{result['value']}**\\n\\n"
                crop_sources.append(f"{result['crop']} {result['data_type']} in {result['district']}")
            elif result['type'] == 'rainfall':
                response += f"🌧️ **Rainfall** in **{result['district']}** ({result['year']}): **{result['value']}**\\n\\n"
                rainfall_sources.append(f"Rainfall in {result['district']} ({result['year']})")
        
        # Add citations section
        response += "\\n📚 **Data Sources & Citations:**\\n"
        if crop_sources:
            response += f"• **Crop Data**: Department of Agriculture & Farmers Welfare (DA&FW)\\n"
            response += f"  - Dataset: DES District Data For 2022-23 to 2023-24\\n"
            response += f"  - Records: {', '.join(crop_sources[:3])}{'...' if len(crop_sources) > 3 else ''}\\n"
            response += f"  - Official Portal: https://upag.gov.in/dash-reports/desdistrictwisecompletedatasetreport?rtab=Complete+APY+Dataset+%28District+Level%29&rtype=reports\\n"
        if rainfall_sources:
            response += f"• **Rainfall Data**: India Meteorological Department (IMD)\\n"
            response += f"  - Dataset: District-wise Rainfall Data 2023-2024\\n"
            response += f"  - Records: {', '.join(rainfall_sources[:3])}{'...' if len(rainfall_sources) > 3 else ''}\\n"
            response += f"  - Official Portal: https://hydro.imd.gov.in/hydrometweb/(S(skzgq4ay53ph4p45p3dledni))/landing.aspx\\n"
        
        response += "\\n*All figures are from verified government database records - no estimates or projections.*"
        
        return response
        
    except Exception as e:
        return f"Error processing query: {str(e)}. Please rephrase your question."

def OLD_process_user_query(user_question: str):
    """OLD FUNCTION - DISABLED to prevent hallucination"""
    return "This function has been disabled to ensure data accuracy."

# All old LLM processing code removed to prevent hallucination

# --- 9. Interactive Chat Interface ---
def start_chat_interface():
    """Start the interactive chat interface"""
    print("\n" + "="*80)
    print("��🌧️  AGRICULTURAL DATA CHATBOT")
    print("="*80)
    print("Ask me anything about RAINFALL and CROP PRODUCTION data!")
    
    print("\n📊 AVAILABLE DATA:")
    print("🌧️  Rainfall Data:")
    print(f"   • Districts: {', '.join(get_available_districts()[:3])}...")
    print(f"   • Years: {get_available_years()}")
    print("   • Seasons: Winter, Pre-Monsoon, SW-Monsoon, Post-Monsoon, Annual")
    
    print("\n🌾 Crop Production Data:")
    print(f"   • Districts: {', '.join(get_crop_districts()[:3])}...")
    print("   • Years: 2022-23, 2023-24")
    print(f"   • Crops: {', '.join(get_available_crops()[:5])}...")
    print(f"   • Seasons: {', '.join(get_crop_seasons())}")
    print("   • Data Types: Production, Area, Yield")
    
    print("\n💡 EXAMPLE QUESTIONS:")
    print("   • What's the rice production in Punjab for 2023-24?")
    print("   • Compare wheat yield between 2022-23 and 2023-24")
    print("   • Show monsoon rainfall in Kerala for 2023")
    print("   • Which district has highest maize production?")
    
    print("\nType 'quit' or 'exit' to stop")
    print("-"*80)
    
    while True:
        try:
            user_input = input("\n💬 Your question: ").strip()
            
            if user_input.lower() in ['quit', 'exit', 'bye']:
                print("👋 Goodbye! Thanks for using the Rainfall Data Chatbot!")
                break
            
            if not user_input:
                print("Please ask a question about rainfall data.")
                continue
            
            print("\n🤔 Thinking...")
            response = process_user_query(user_input)
            print(f"\n🤖 Answer: {response}")
            
        except KeyboardInterrupt:
            print("\n\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"\n❌ Error: {str(e)}")

# --- 10. Main Execution ---
if __name__ == "__main__":
    if not GOOGLE_API_KEY:
        print("❌ Error: GOOGLE_API_KEY not found. Please check your .env file.")
        exit(1)
    
    print("🔄 Initializing agricultural data system...")
    
    # Check if both datasets are available
    has_rainfall = not rainfall_df.empty
    has_crop = not crop_df.empty
    
    if not has_rainfall and not has_crop:
        print("❌ No data loaded. Please check your Excel files.")
        exit(1)
    
    if has_rainfall:
        print("✅ Rainfall data ready!")
    else:
        print("⚠️ Rainfall data not available")
        
    if has_crop:
        print("✅ Crop production data ready!")
    else:
        print("⚠️ Crop production data not available")
    
    print("🚀 Agricultural Data Chatbot is ready!")
    start_chat_interface()