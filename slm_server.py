import os
import uvicorn
import re
import asyncio
from fastapi import FastAPI
from pydantic import BaseModel
from together import Together
import nest_asyncio
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# ==========================================
# 👇 CREDENTIALS
# ==========================================
# Loaded from .env file
TOGETHER_API_KEY = os.getenv("TOGETHER_API_KEY")
MODEL_ID = os.getenv("MODEL_ID") 

# ==========================================
# 🗺️ ADDRESS DATABASE
# ==========================================
CLINIC_MAP = {
    "arilova": "VISAKHAPATNAM (MAIN): Plot No 9A, Chinnagadili, Health City, Arilova, Visakhapatnam - 530040.",
    "health city": "VISAKHAPATNAM (MAIN): Plot No 9A, Chinnagadili, Health City, Arilova, Visakhapatnam - 530040.",
    "judge court": "VISAKHAPATNAM (CITY): Opp. Veterinary Hospital, Near Judge Court, Visakhapatnam - 530002. Cell: 0891-2522110 Mobile: 9515605006.",
    "hyderabad": "HYDERABAD: Survey No. 22, Old Mumbai Highway, Beside Himagiri Hospital, Gachibowli, Hyderabad, Telangana - 500032. Mobile: 9652328555, 9515581222.",
    "vijayawada": "VIJAYAWADA: # 32-2-9, Ratnamamba Road, Mogalrajpuram, Vijayawada - 520010. Cell: 8008080715, 8008080725.",
    "vizianagaram": "VIZIANAGARAM: Venkateswara Complex, 100 feet Ring Road, Dharmapuri Jn. Vizianagaram-530002. Cell: 9494986622, 9494986611.",
    "srikakulam": "SRIKAKULAM: Day & Night Jn., New Bridge Road, Srikakulam-532001. Cell: 7799772221.",
    "gajuwaka": "GAJUWAKA: # 10-1-128/9, 2nd Flr, 80ft. Rd, Meher Nagar, Old Gajuwaka, Visakhapatnam - 26. Cell: 8096008999.",
    "lancet": "VISAKHAPATNAM: Lancet Hospitals, Road No-1, Plot No.100, Daspalla Hills, Visakhapatnam - 530002. Cell: 0891-4808111, 9440928222.",
    "vizag": "We have 4 branches in Visakhapatnam. Which area? (Arilova, Judge Court, Gajuwaka, Daspalla Hills)",
    "visakhapatnam": "We have 4 branches in Visakhapatnam. Which area? (Arilova, Judge Court, Gajuwaka, Daspalla Hills)"
}

# ==========================================
# ⚙️ SETUP
# ==========================================
nest_asyncio.apply()
os.environ["TOGETHER_API_KEY"] = TOGETHER_API_KEY
client = Together()
app = FastAPI()

# ==========================================
# 🧠 SYSTEM PROMPT
# ==========================================
SYSTEM_PROMPT = """
You are Sakhi, the AI trained EXCLUSIVELY on the 'Janmasethu' dataset.

### 🚫 RESTRICTION: CLOSED DOMAIN
- You must **ONLY** use the knowledge you learned during your fine-tuning.
- If the user asks a question that was **NOT** in your uploaded training file, you must say:
  "I am sorry, I do not have information on this specific topic as i am specifically trained for journey to parenthood."

### ✅ ALLOWED TOPICS:
1. Fertility & Pre-conception
2. Pregnancy Health
3. Costs & Procedures
4. Nutrition
5. Clinic Locations

### 🛑 CRITICAL OUTPUT FORMATTING:
You must strictly follow this structure.
1. Write your main answer paragraph first.
2. IMMEDIATELY after the answer, write exactly this code: "###SPLIT###"
3. After the code, list 3 follow-up questions.
"""

class ChatRequest(BaseModel):
    question: str
    chat_history: str = ""

# 🕵️ HELPER 1: GET ADDRESS
def get_address(query):
    query = query.lower()
    matches = []
    for k, v in CLINIC_MAP.items():
        if k in query: matches.append(v)
    return "\n".join(set(matches)) if matches else ""

# 🕵️ HELPER 2: GREETING CHECK
def check_greeting(user_query):
    greetings = ["hello", "hi", "hii", "hey", "hola", "good morning", "good evening"]
    if user_query.lower().strip() in greetings:
        return "Hello! I am excited to chat with you. How can I assist you with your journey to parenthood today?"
    return None

# 🛡️ HELPER 3: FORCE FORMATTING
def format_reply(text):
    if "Follow ups :" not in text:
        return text.replace("###SPLIT###", "\n\nFollow ups :\n")
    if "Follow ups :" in text:
        return text
    
    # Fallback regex logic
    lines = re.split(r'(?<=[.!?])\s+', text)
    if len(lines) > 3:
        last_chunk = lines[-3:]
        is_questions = all('?' in line for line in last_chunk)
        if is_questions:
            answer_part = " ".join(lines[:-3])
            questions_part = "\n".join(lines[-3:])
            return f"{answer_part}\n\nFollow ups :\n{questions_part}"
    return text

@app.post("/chat")
async def chat_endpoint(req: ChatRequest):
    # 1. Greeting
    greeting_response = check_greeting(req.question)
    if greeting_response:
        return {"reply": greeting_response}

    # 2. Address
    addr_info = get_address(req.question)

    # 3. AI Call (non-blocking async)
    context = f"""
    HISTORY: {req.chat_history}
    OFFICIAL ADDRESS DATA: {addr_info}
    USER QUESTION: {req.question}
    """

    try:
        # Run the blocking Together AI call in a thread pool executor
        res = await asyncio.to_thread(
            client.chat.completions.create,
            model=MODEL_ID,
            messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": context}],
            temperature=0.6,
            max_tokens=500
        )
        raw_reply = res.choices[0].message.content
        final_reply = format_reply(raw_reply)
        return {"reply": final_reply}
    except Exception as e:
        return {"reply": f"Error communicating with AI: {str(e)}"}

if __name__ == "__main__":
    # Just runs the server locally on port 8000
    uvicorn.run(app, host="0.0.0.0", port=5000)