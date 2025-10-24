import streamlit as st
import pandas as pd
import numpy as np
from dotenv import load_dotenv
import os
import sys

# Load environment variables
load_dotenv()

# Import the actual chatbot functionality from gemini.py
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from gemini import process_user_query as gemini_process_query

# Set page configuration
st.set_page_config(
    page_title="🌾 Agricultural Data Chatbot",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Force dark theme
st.markdown("""
<script>
document.body.style.backgroundColor = '#1e1e1e';
document.body.style.color = '#ffffff';
</script>
""", unsafe_allow_html=True)

# Custom CSS for better styling with dark theme
st.markdown("""
<style>
    /* Dark theme for main content */
    .main {
        background-color: #1e1e1e;
        color: #ffffff;
    }
    
    /* Sidebar dark theme */
    .css-1d391kg {
        background-color: #2d2d2d;
    }
    
    /* Main header styling */
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        text-align: center;
        color: #4CAF50;
        margin-bottom: 2rem;
        text-shadow: 2px 2px 4px rgba(0,0,0,0.5);
    }
    
    /* Chat message containers */
    .chat-message {
        padding: 1.2rem;
        border-radius: 10px;
        margin: 1rem 0;
        display: flex;
        flex-direction: column;
        box-shadow: 0 2px 8px rgba(0,0,0,0.3);
    }
    
    /* User message styling */
    .user-message {
        background: linear-gradient(135deg, #2c3e50 0%, #34495e 100%);
        border-left: 4px solid #3498db;
        color: #ecf0f1;
    }
    
    /* Bot message styling */
    .bot-message {
        background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 100%);
        border-left: 4px solid #3b82f6;
        color: #ffffff;
    }
    
    /* Citation box styling */
    .citation-box {
        background-color: #34495e;
        border: 1px solid #4CAF50;
        border-radius: 8px;
        padding: 1rem;
        margin-top: 1rem;
        font-size: 0.875rem;
        color: #ecf0f1;
    }
    
    /* Data table styling */
    .data-table {
        margin: 1rem 0;
        background-color: #2c3e50;
        border-radius: 8px;
        padding: 1rem;
    }
    
    /* Metric cards with better contrast */
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 1.2rem;
        border-radius: 10px;
        text-align: center;
        margin: 0.5rem;
        box-shadow: 0 4px 12px rgba(0,0,0,0.3);
    }
    
    /* Input text area dark theme */
    .stTextArea > div > div > textarea {
        background-color: #2c3e50;
        color: #ecf0f1;
        border: 2px solid #4CAF50;
        border-radius: 8px;
    }
    
    /* Button styling */
    .stButton > button {
        background: linear-gradient(135deg, #4CAF50 0%, #45a049 100%);
        color: white;
        border: none;
        border-radius: 8px;
        padding: 0.6rem 1.2rem;
        font-weight: bold;
        box-shadow: 0 2px 6px rgba(0,0,0,0.2);
        transition: all 0.3s ease;
    }
    
    .stButton > button:hover {
        background: linear-gradient(135deg, #45a049 0%, #4CAF50 100%);
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(0,0,0,0.3);
    }
    
    /* Sidebar styling */
    .css-1lcbmhc {
        background-color: #2d2d2d;
        padding: 1rem;
    }
    
    /* Metric values styling */
    .css-1wivap2 {
        color: #4CAF50 !important;
        font-weight: bold;
        font-size: 1.5rem;
    }
    
    /* Text elements dark theme */
    .stMarkdown {
        color: #ecf0f1;
    }
    
    /* Links styling */
    a {
        color: #3498db !important;
        text-decoration: none;
    }
    
    a:hover {
        color: #2980b9 !important;
        text-decoration: underline;
    }
    
    /* Form styling */
    .stForm {
        background-color: #34495e;
        border-radius: 10px;
        padding: 1rem;
        border: 2px solid #4CAF50;
    }
    
    /* Success/error message styling */
    .stSuccess {
        background-color: #27ae60;
        color: white;
        border-radius: 8px;
    }
    
    .stError {
        background-color: #e74c3c;
        color: white;
        border-radius: 8px;
    }
    
    .stWarning {
        background-color: #f39c12;
        color: white;
        border-radius: 8px;
    }
    
    .stInfo {
        background-color: #3498db;
        color: white;
        border-radius: 8px;
    }
</style>
""", unsafe_allow_html=True)

# Global variables for data storage
if 'rainfall_df' not in st.session_state:
    st.session_state.rainfall_df = pd.DataFrame()
if 'crop_df' not in st.session_state:
    st.session_state.crop_df = pd.DataFrame()
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []
if 'data_loaded' not in st.session_state:
    st.session_state.data_loaded = False

def load_rainfall_data():
    """Load rainfall data from Excel files silently"""
    try:
        # Load both 2023 and 2024 data
        df_2023 = pd.read_excel("2023.xlsx")
        df_2024 = pd.read_excel("2024.xlsx")
        
        # Combine the dataframes
        rainfall_df = pd.concat([df_2023, df_2024], ignore_index=True)
        
        st.session_state.rainfall_df = rainfall_df
        return True, len(rainfall_df)
    except Exception as e:
        # Silent loading - no UI errors
        return False, 0

def load_crop_production_data():
    """Load and process crop production data from Excel file"""
    try:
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
        
        st.session_state.crop_df = df
        return True, len(df)
    except Exception as e:
        # Silent loading - no UI errors
        return False, 0

# REMOVED: All hardcoded functions - everything now goes through Gemini LLM in gemini.py

def process_user_query(user_question: str):
    """Process user question using the actual Gemini chatbot."""
    
    try:
        # Use the actual Gemini chatbot from gemini.py
        return gemini_process_query(user_question)
        
    except Exception as e:
        return f"Error processing query: {str(e)}. Please rephrase your question."

def display_chat_message(message, is_user=True):
    """Display a chat message with proper styling"""
    if is_user:
        st.markdown(f"""
        <div class="chat-message user-message">
            <strong>🧑‍🌾 You:</strong><br>
            <div style="margin-top: 0.5rem; line-height: 1.6;">{message}</div>
        </div>
        """, unsafe_allow_html=True)
    else:
        # Process message to handle markdown-style bold formatting and line breaks
        formatted_message = message
        
        # Handle double line breaks for paragraphs
        formatted_message = formatted_message.replace('\n\n', '<br><br>')
        
        # Handle single line breaks 
        formatted_message = formatted_message.replace('\n', '<br>')
        
        # Handle escaped newlines
        formatted_message = formatted_message.replace('\\n\\n', '<br><br>')
        formatted_message = formatted_message.replace('\\n', '<br>')
        
        # Handle bold formatting (convert **text** to <strong>text</strong>)
        import re
        formatted_message = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', formatted_message)
        
        st.markdown(f"""
        <div class="chat-message bot-message">
            <strong>🤖 Agricultural Expert:</strong><br>
            <div style="margin-top: 0.5rem; line-height: 1.6;">{formatted_message}</div>
        </div>
        """, unsafe_allow_html=True)

# Main Streamlit App
def main():
    # Auto-load data in background if not already loaded
    if not st.session_state.data_loaded:
        # Load data silently in background
        load_rainfall_data()
        load_crop_production_data()
        st.session_state.data_loaded = True
    
    # Header
    st.markdown('<h1 class="main-header">🌾 Agricultural Data Chatbot</h1>', unsafe_allow_html=True)
    st.markdown("### Ask me anything about rainfall and crop production data!")
    
    # Minimal sidebar
    with st.sidebar:
        st.markdown("---")
        st.markdown("� **Ask anything about:**")
        st.markdown("• Rainfall data and patterns")
        st.markdown("• Crop production statistics") 
        st.markdown("• Agricultural insights")
    
    # Main chat interface (single column for cleaner look)
    # Chat history
    st.subheader("💬 Chat History")
    
    # Display chat history
    for i, (user_msg, bot_msg) in enumerate(st.session_state.chat_history):
        display_chat_message(user_msg, is_user=True)
        display_chat_message(bot_msg, is_user=False)
    
    # Input form
    with st.form("chat_form", clear_on_submit=True):
        user_input = st.text_area(
            "Ask your question:",
            placeholder="e.g., What's the rainfall data for Delhi and why?",
            height=100
        )
        submitted = st.form_submit_button("🚀 Ask Question", type="primary")
        
        if submitted and user_input:
            # Process the query
            with st.spinner("🤔 Thinking..."):
                response = process_user_query(user_input)
            
            # Add to chat history
            st.session_state.chat_history.append((user_input, response))
            
            # Rerun to display the new messages
            st.rerun()
    
    # Footer
    st.markdown("---")
    st.markdown("### 📚 Data Sources")
    st.markdown("""
    - **Crop Data**: [Department of Agriculture & Farmers Welfare](https://upag.gov.in/dash-reports/desdistrictwisecompletedatasetreport?rtab=Complete+APY+Dataset+%28District+Level%29&rtype=reports)
    - **Rainfall Data**: [India Meteorological Department](https://hydro.imd.gov.in/hydrometweb/)
    """)

if __name__ == "__main__":
    main()