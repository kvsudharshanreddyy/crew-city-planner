# 🏙️ Crew City Planner

An intelligent AI-powered township planning application that helps users design low-budget, sustainable townships in India. Using a "Crew" of specialized AI agents, the app balances construction costs, material selection, and environmental impact.

## 🚀 Features

- **Multi-Agent AI Crew**:
  - **🏗️ Builder**: Suggests house counts, sizes, and layout parameters.
  - **🧱 Raw Material Supplier**: Recommends material tiers (Basic/Standard/Premium) based on budget.
  - **💰 Finance Manager**: monitors the ₹10,00,000 (10 Lakhs) budget strictly.
  - **🌿 Environmental Check**: Pre-computes and reviews sustainability and green area scores.
- **Dynamic Feedback Loop**: AI suggestions automatically update the township's state and visual metrics.
- **Real-time Cost Calculation**: Instantly see how layout changes affect the total project cost.
- **Sustainability Scoring**: Tracks green-to-built-up ratios to ensure eco-friendly designs.

## 🛠️ Tech Stack

- **Backend**: Python, FastAPI
- **Frontend**: HTML5 (Jinja2 Templates), Vanilla CSS
- **AI Engine**: OpenAI GPT-4o-mini
- **Environment**: Dotenv for secure API management

## 📦 Installation

1. **Clone the repository**:
   ```bash
   git clone https://github.com/kvsudharshanreddyy/crew-city-planner.git
   cd crew-city-planner
   ```

2. **Set up a Virtual Environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure Environment Variables**:
   Create a `.env` file in the root directory and add your OpenAI API key:
   ```env
   OPENAI_API_KEY=your_openai_api_key_here
   ```

## 🚦 How to Run

1. Start the FastAPI server:
   ```bash
   python main.py
   ```
2. Open your browser and navigate to:
   `http://127.0.0.1:8000`

## 🏗️ How it Works

1. **Input**: Send a message to the "Crew" or a specific agent (e.g., "Build 4 houses and a small park").
2. **AI Processing**: The Builder agent parses its instructions and returns structured data.
3. **State Sync**: The system extracts parameters from the AI's response and updates the global town state.
4. **Calculations**: Total cost and environmental scores are instantly recalculated.
5. **Review**: The Finance and Environmental agents provide immediate feedback on whether the plan is viable.

---
*Created for the City Planner Hackathon.*