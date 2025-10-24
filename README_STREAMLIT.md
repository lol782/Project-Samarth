# 🌾 Agricultural Data Chatbot - Streamlit UI

A comprehensive web-based agricultural data analysis chatbot with intelligent reasoning capabilities and Perplexity-style citations.

## ✨ Features

### 🤖 **Dual Intelligence System**
- **📊 Analytical Queries**: Get data-driven rankings and statistics
- **🧠 Intelligent Reasoning**: Understand agricultural patterns and logic

### 📚 **Perplexity-Style Citations**
- **🔗 Official Government Sources**: Direct links to DA&FW and IMD portals
- **📊 Data Transparency**: Column specifications, record counts, quality indicators
- **✅ Source Verification**: Users can verify every piece of information

### 🎯 **Query Types**

#### **Analytical Queries:**
- "Which district has highest maize production?"
- "Top 5 rice producing areas"
- "Best wheat yield districts in 2023-24"

#### **Intelligent Insights:**
- "Why is Uttarakhand more susceptible to rain than plains?"
- "Rice production in plains vs hills"
- "Wheat belt analysis"

## 🚀 **How to Run**

### 1. **Install Dependencies**
```bash
pip install -r requirements.txt
```

### 2. **Set Up Environment**
Create a `.env` file with your API keys:
```
GOOGLE_API_KEY=your_google_api_key_here
```

### 3. **Launch Streamlit App**
```bash
streamlit run streamlit_app.py
```

### 4. **Access the App**
Open your browser and navigate to: `http://localhost:8501`

## 📊 **Data Sources**

### **🌾 Crop Production Data**
- **Source**: Department of Agriculture & Farmers Welfare (DA&FW)
- **Dataset**: DES District Data For 2022-23 to 2023-24
- **Coverage**: 19 crops, 733+ districts, 2 years
- **Portal**: [Official DA&FW Data Portal](https://upag.gov.in/dash-reports/desdistrictwisecompletedatasetreport?rtab=Complete+APY+Dataset+%28District+Level%29&rtype=reports)

### **🌧️ Rainfall Data**
- **Source**: India Meteorological Department (IMD)
- **Dataset**: District-wise Rainfall Data 2023-2024
- **Coverage**: 796+ districts, seasonal patterns
- **Portal**: [Official IMD Portal](https://hydro.imd.gov.in/hydrometweb/)

## 💡 **Usage Guide**

### **Step 1: Load Data**
- Click "🔄 Load Agricultural Data" in the sidebar
- Wait for data loading confirmation

### **Step 2: Ask Questions**
- Use the chat interface to ask questions
- Try both analytical and reasoning queries
- Use quick action buttons for common questions

### **Step 3: Explore Results**
- View data with proper citations
- Click on official source links for verification
- Explore chat history for previous queries

## 🎨 **UI Features**

### **📱 Responsive Design**
- Clean, modern interface
- Mobile-friendly layout
- Intuitive navigation

### **💬 Chat Interface**
- Real-time conversation flow
- Message history
- Proper formatting for bold text (`**text**`)

### **📊 Data Dashboard**
- Live statistics in sidebar
- Quick access to data overview
- Example questions for guidance

### **🔗 Citation Display**
- Professional citation format
- Clickable source links
- Data quality indicators

## 🛠️ **Technical Architecture**

### **Frontend**: Streamlit Web UI
### **Backend**: Python with pandas data processing
### **Data**: Excel files with agricultural statistics
### **Citations**: Direct government portal integration

## 📁 **File Structure**
```
├── streamlit_app.py          # Main Streamlit application
├── gemini.py                 # Original console chatbot
├── requirements.txt          # Python dependencies
├── .env                      # Environment variables (API keys)
├── 2023.xlsx                 # Rainfall data 2023
├── 2024.xlsx                 # Rainfall data 2024
└── DES-District-Data-For-2022-23-to-2023-24.xlsx  # Crop data
```

## 🎯 **Key Benefits**

✅ **No Hallucination**: Returns only verified database values  
✅ **Full Transparency**: Perplexity-style source citations  
✅ **Intelligent Analysis**: Both data retrieval and reasoning  
✅ **Government Sources**: Official DA&FW and IMD data portals  
✅ **User-Friendly**: Clean web interface with real-time chat  
✅ **Comprehensive Coverage**: 19 crops, 700+ districts, multiple years

## 🔧 **Troubleshooting**

### **Data Loading Issues**
- Ensure Excel files are in the same directory
- Check file permissions and accessibility

### **Citation Links**
- Verify internet connection for external links
- Government portals may have session timeouts

### **Performance**
- Large datasets may take time to load initially
- Consider data caching for production deployment

---

**Built with ❤️ for Indian Agriculture** 🇮🇳🌾