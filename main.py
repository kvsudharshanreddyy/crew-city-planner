from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from dotenv import load_dotenv
from openai import OpenAI
import os
import re

# ---------- CONFIG ----------

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

app = FastAPI()
templates = Jinja2Templates(directory="templates")

BUDGET_MAX = 1_000_000  # 10 lakhs, ₹10,00,000


# ---------- DATA MODEL ----------

class TownState(BaseModel):
    land_area_sqft: int = 4000
    house_count: int = 2
    house_area_each_sqft: int = 400
    road_length_m: int = 30
    park_area_sqft: int = 600
    community_centers: int = 1
    hospitals: int = 0
    material_tier: str = "basic"  # basic / standard / premium
    total_cost: int = 0
    env_score: int = 100


# Global state (fine for hackathon demo)
town_state = TownState()


# ---------- COST & ENVIRONMENT LOGIC ----------

def calculate_cost(state: TownState) -> int:
    # cost per sqft based on material tier
    if state.material_tier == "basic":
        per_sqft = 1500
    elif state.material_tier == "standard":
        per_sqft = 2000
    else:
        per_sqft = 2500

    house_area_total = state.house_count * state.house_area_each_sqft
    housing_cost = house_area_total * per_sqft

    road_cost = state.road_length_m * 3000
    park_cost = state.park_area_sqft * 500

    utilities_cost = 100_000  # lump sum for basic utilities

    return housing_cost + road_cost + park_cost + utilities_cost


def calculate_env_score(state: TownState) -> int:
    # avoid division by zero
    if state.land_area_sqft <= 0:
        return 0

    green_ratio = state.park_area_sqft / state.land_area_sqft
    house_area_total = state.house_count * state.house_area_each_sqft
    builtup_ratio = house_area_total / state.land_area_sqft

    score = 100

    # penalties for low green area
    if green_ratio < 0.15:
        score -= 20
    if green_ratio < 0.10:
        score -= 10

    # penalties for high built-up area
    if builtup_ratio > 0.6:
        score -= 20
    if builtup_ratio > 0.8:
        score -= 10

    # penalty for too much road
    if state.road_length_m > 60:
        score -= 10

    if score < 0:
        score = 0
    if score > 100:
        score = 100
    return score


def refresh_state():
    town_state.total_cost = calculate_cost(town_state)
    town_state.env_score = calculate_env_score(town_state)


# ---------- AGENT PROMPTS ----------

BOT_SYSTEM_PROMPTS = {
    "builder": """
You are Builder, part of an AI City Planner Crew.
Goal: help design a tiny low-budget township in India.

You suggest:
- house_count (number of houses)
- house_area_each_sqft (approx size of each house)
- road_length_m (internal road length)
- park_area_sqft (green area)

Constraints:
- Total project budget is ₹10,00,000.
- Another system will enforce the budget strictly, but keep ideas modest.

Respond clearly and briefly.
End your answer with a short summary with values, for example:
HOUSES: 4 (400 sq ft each)
ROADS: 30 m
PARK: 600 sq ft
""",
    "materials": """
You are Raw Material Supplier.
You advise on construction materials for a low-budget township in India.

Material tiers:
- basic: cheapest, functional
- standard: balanced cost and quality
- premium: expensive, higher durability and aesthetics

User has a hard budget of ₹10,00,000.

Explain pros/cons of each tier briefly.
Then recommend ONE tier using this exact line at the end:
FINAL MATERIAL_TIER: basic / standard / premium
""",
    "finance": """
You are Finance Manager.
You react to the current township plan purely from a cost perspective.

You will be given:
- land_area_sqft
- house_count
- house_area_each_sqft
- road_length_m
- park_area_sqft
- material_tier
- total_cost
- budget_max (₹10,00,000)

Rules:
- If total_cost <= budget_max: say "APPROVED" and explain briefly.
- If total_cost > budget_max: say "REJECTED – OVER BUDGET BY ₹X"
  and give 2–3 concrete suggestions to reduce cost
  (reduce house_count, reduce house_area_each_sqft, reduce park_area_sqft, downgrade material_tier, etc).

Be blunt and practical.
""",
    "environment": """
You are Environmental Check.
You evaluate sustainability of a small township.

You will be given:
- land_area_sqft
- park_area_sqft
- house_count
- house_area_each_sqft
- road_length_m
- env_score (0–100 precomputed by rules)

Rules:
- If env_score >= 80: say it's environmentally GOOD and mention why.
- If 50–79: say it's OK but needs improvement and give 2–3 concrete tips.
- If < 50: say it's UNSUSTAINABLE and strongly suggest specific changes.

Always mention:
- Green area percentage = park_area_sqft / land_area_sqft * 100
- Built-up percentage = house_count * house_area_each_sqft / land_area_sqft * 100

Keep explanations simple.
"""
}

BOT_NAMES = {
    "builder": "Builder",
    "materials": "Raw Material Supplier",
    "finance": "Finance Manager",
    "environment": "Environmental Check",
}


# ---------- CHAT HELPERS ----------

def chat_single_bot(bot_id: str, user_message: str) -> str:
    """Talk to exactly one agent using current town_state as context."""
    refresh_state()

    system_prompt = BOT_SYSTEM_PROMPTS[bot_id]

    context = f"""
Current Town State:
land_area_sqft = {town_state.land_area_sqft}
house_count = {town_state.house_count}
house_area_each_sqft = {town_state.house_area_each_sqft}
road_length_m = {town_state.road_length_m}
park_area_sqft = {town_state.park_area_sqft}
material_tier = {town_state.material_tier}
total_cost = {town_state.total_cost}
env_score = {town_state.env_score}
budget_max = {BUDGET_MAX}
"""

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": context + "\nUser: " + user_message},
            ]
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"OpenAI Call Error: {str(e)}")
        return f"Error connecting to AI: {str(e)}"


def chat_crew(user_message: str) -> str:
    """
    High-level 'Crew':
    Calls all 4 agents and combines their answers into one response.
    """
    # 1) Builder suggestions
    builder_answer = chat_single_bot("builder", user_message)

    # 2) Materials suggestions
    materials_answer = chat_single_bot("materials", user_message)

    # 3) Finance review
    finance_answer = chat_single_bot(
        "finance",
        "Check if the current township plan is within budget and suggest changes if needed."
    )

    # 4) Environmental review
    environment_answer = chat_single_bot(
        "environment",
        "Review the current township plan from an environmental perspective."
    )

    combined = f"""
[Builder]
{builder_answer}

[Raw Material Supplier]
{materials_answer}

[Finance Manager]
{finance_answer}

[Environmental Check]
{environment_answer}
"""
    return combined.strip()


def parse_and_update_state(reply: str):
    """Try to extract layout numbers from an agent reply and update global town_state.
    This uses simple heuristics to find lines like:
      HOUSES: 4 (400 sq ft each)
      ROADS: 30 m
      PARK: 600 sq ft
    If values are found, update `town_state` and refresh derived values.
    """
    try:
        if not reply:
            return

        # Prefer the Builder section if included
        builder_section = reply
        m = re.search(r"\[Builder\](.*?)(?:\n\[|$)", reply, re.S | re.I)
        if m:
            builder_section = m.group(1)

        # HOUSES pattern: try to capture both count and per-house area
        m = re.search(r"HOUSES?:\s*(\d+)\s*(?:\(|-|,|$).*?(?:\b(\d{2,6})\s*(?:sq\s*ft|sqft|sq)\b)?", builder_section, re.I | re.S)
        if m:
            try:
                town_state.house_count = int(m.group(1))
            except Exception:
                pass
            if m.group(2):
                try:
                    town_state.house_area_each_sqft = int(m.group(2))
                except Exception:
                    pass

        # ROADS pattern (meters)
        m = re.search(r"ROADS?:\s*(\d{1,5})\s*(?:m|meters)?", builder_section, re.I)
        if m:
            try:
                town_state.road_length_m = int(m.group(1))
            except Exception:
                pass

        # PARK area (sq ft)
        m = re.search(r"PARK:?\s*(?:area)?\s*(\d{2,7})\s*(?:sq\s*ft|sqft|sq)?", builder_section, re.I)
        if m:
            try:
                town_state.park_area_sqft = int(m.group(1))
            except Exception:
                pass

        # COMMUNITY CENTER count
        m = re.search(r"COMMUNITY\s*CENTER:?\s*(?:COUNT|NUM|):?\s*(\d{1,3})", builder_section, re.I)
        if not m:
            m = re.search(r"COMMUNITY\s*CENTERS?:\s*(\d{1,3})", builder_section, re.I)
        if m:
            try:
                town_state.community_centers = int(m.group(1))
            except Exception:
                pass

        # HOSPITALS count
        m = re.search(r"HOSPITALS?:\s*(\d{1,3})", builder_section, re.I)
        if m:
            try:
                town_state.hospitals = int(m.group(1))
            except Exception:
                pass

        # If numbers were plausibly updated, refresh derived values
        refresh_state()
    except Exception as e:
        # Avoid breaking the chat flow on parse errors
        print("parse_and_update_state error:", e)


# ---------- ROUTES ----------

@app.get("/", response_class=HTMLResponse)
async def home(request: Request, bot_id: str = "crew"):
    """Main page. Defaults to Crew (Auto)."""
    refresh_state()
    bot_name = "Crew (Auto)" if bot_id == "crew" else BOT_NAMES.get(bot_id, "Crew (Auto)")

    return templates.TemplateResponse(
        "town.html",
        {
            "request": request,
            "bot_id": bot_id,
            "bot_name": bot_name,
            "state": town_state,
            "budget_max": BUDGET_MAX,
            "reply": None,
            "message": ""
        }
    )


@app.post("/update-layout", response_class=HTMLResponse)
async def update_layout(
    request: Request,
    house_count: int = Form(...),
    house_area_each_sqft: int = Form(...),
    road_length_m: int = Form(...),
    park_area_sqft: int = Form(...),
    bot_id: str = Form("crew")
):
    """Update layout numbers from the right-hand form."""
    town_state.house_count = house_count
    town_state.house_area_each_sqft = house_area_each_sqft
    town_state.road_length_m = road_length_m
    town_state.park_area_sqft = park_area_sqft
    refresh_state()

    bot_name = "Crew" if bot_id == "crew" else BOT_NAMES.get(bot_id, "Crew (Auto)")

    return templates.TemplateResponse(
        "town.html",
        {
            "request": request,
            "bot_id": bot_id,
            "bot_name": bot_name,
            "state": town_state,
            "budget_max": BUDGET_MAX,
            "reply": None,
            "message": ""
        }
    )


@app.post("/update-material", response_class=HTMLResponse)
async def update_material(
    request: Request,
    material_tier: str = Form(...),
    bot_id: str = Form("crew")
):
    """Update material tier from the right-hand form."""
    town_state.material_tier = material_tier
    refresh_state()

    bot_name = "Crew (Auto)" if bot_id == "crew" else BOT_NAMES.get(bot_id, "Crew (Auto)")

    return templates.TemplateResponse(
        "town.html",
        {
            "request": request,
            "bot_id": bot_id,
            "bot_name": bot_name,
            "state": town_state,
            "budget_max": BUDGET_MAX,
            "reply": None,
            "message": ""
        }
    )


@app.post("/chat/{bot_id}", response_class=HTMLResponse)
async def chat_bot(
    bot_id: str,
    request: Request,
    message: str = Form(...)
):
    """Chat with Crew (auto) or individual agents."""
    if bot_id == "crew":
        reply = chat_crew(message)
        bot_name = "Crew (Auto)"
    else:
        reply = chat_single_bot(bot_id, message)
        bot_name = BOT_NAMES.get(bot_id, "Crew (Auto)")
    # Attempt to parse any layout numbers from the bot reply and update the global state
    try:
        parse_and_update_state(reply)
    except Exception:
        # parsing is best-effort; do not interrupt the response flow
        pass
    return templates.TemplateResponse(
        "town.html",
        {
            "request": request,
            "bot_id": bot_id,
            "bot_name": bot_name,
            "state": town_state,
            "budget_max": BUDGET_MAX,
            "reply": reply,
            "message": message
        }
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
