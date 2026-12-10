import time
import uuid
import datetime
import os
import json
import math
import re
from openai import OpenAI

client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")

MODEL = "qwen2.5:7b"
HELPER_MODEL = "qwen2.5:3b"     # 🧩 small, fast brain for simple jobs
MAX_STEPS = 4      # 🛑 safety limit: max rounds of hands per customer message
LOGGING = True                  # 📜 turn the diary on/off
LOG_FILE = "chat_logs.jsonl"

# 📒 THE NOTEBOOK (RAG)
EMBED_MODEL = "nomic-embed-text"
MIN_SCORE = 0.60      # 🎚️ pages less similar than this are ignored (we'll tune it!)

def embed(text, kind="query"):
    prefix = "search_query: " if kind == "query" else "search_document: "
    r = client.embeddings.create(model=EMBED_MODEL, input=prefix + text)
    return r.data[0].embedding

def closeness(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    size_a = math.sqrt(sum(x * x for x in a))
    size_b = math.sqrt(sum(y * y for y in b))
    return dot / (size_a * size_b)

# Read the notebook and make the map ONCE, when Sunny starts
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "knowledge.txt"), encoding="utf-8") as f:
# with open("knowledge.txt", encoding="utf-8") as f:
    PAGES = [p.strip() for p in f.read().split("\n\n") if p.strip()]
PAGE_LOCATIONS = [embed(p, kind="document") for p in PAGES]

def search(text, top_k=2):
    q = embed(text)
    scored = sorted(
        ((closeness(q, loc), page) for loc, page in zip(PAGE_LOCATIONS, PAGES)),
        reverse=True,
    )
    return [page for score, page in scored[:top_k] if score >= MIN_SCORE]
    
# 🔍 What should we search for? The last 2 customer messages.
#def search_text(state):
 #   user_msgs = [m["content"] for m in state["messages"]
  #               if isinstance(m, dict) and m.get("role") == "user"]
   # return " ".join(user_msgs[-2:])
    
# ✨ Turn the customer's message into a clear English search question
def rewrite_for_search(state):
    recent = [m for m in state["messages"]
              if isinstance(m, dict) and m.get("role") in ["user", "assistant"] and m.get("content")][-4:]
    convo = "\n".join(f"{m['role']}: {m['content']}" for m in recent)
    r = client.chat.completions.create(
        model=MODEL,
        messages=[
                        {"role": "system", "content":
                """Rewrite the customer's LAST message as one short, clear English question
for searching a shoe shop's help pages. Translate Hindi or Hinglish to English.
Use the conversation to understand follow-up questions.

Questions about orders, delivery, returns, refunds, sizes, payment (UPI, card, cash),
warranty, gift cards, or products are ALWAYS about the shop, even if they are short.
If the message is already a clear English question, return it unchanged.

If the message is a greeting, thanks, small talk, or NOT about the shop,
reply with exactly: NONE

Examples:
"Hello there" -> NONE
"ok thank you so much" -> NONE
"Can you sing a song?" -> NONE
"Is it raining in Mumbai?" -> NONE
"Mera parcel kab tak aayega?" -> When will my order be delivered?
"exchange possible hai?" -> Can I exchange my shoes?

Reply with only the question or NONE."""},
            {"role": "user", "content": convo},
        ],
        temperature=0,
        max_tokens=40,
    )
    return r.choices[0].message.content.strip()

# ✂️ Keep only recent messages, starting at a customer message
def recent_messages(state, keep=12):
    msgs = state["messages"][1:]                   # skip the old system message
    if len(msgs) <= keep:
        return msgs
    cut = len(msgs) - keep
    while cut < len(msgs) and not (isinstance(msgs[cut], dict) and msgs[cut].get("role") == "user"):
        cut += 1                                   # move forward to a customer message
    return msgs[cut:]

# 🏪 Pretend shop database
ORDERS = {
    "1001": {"status": "Shipped", "delivery_date": "Nov 27"},
    "1002": {"status": "Packing", "delivery_date": "Nov 29"},
    "1003": {"status": "Delivered", "delivery_date": "Nov 20"},
}

# ✋ Hands
def get_order_status(order_id):
    order = ORDERS.get(str(order_id))
    if order is None:
        return {"error": "Order not found"}
    return order

def cancel_order(order_id):
    order = ORDERS.get(str(order_id))
    if order is None:
        return {"error": "Order not found"}
    if order["status"] == "Packing":
        order["status"] = "Cancelled"
        return {"success": f"Order {order_id} has been cancelled"}
    if order["status"] in ["Shipped", "Delivered"]:
        return {"error": "Too late to cancel, order already " + order["status"]}
    return {"error": "Order is already " + order["status"]}

# 🔒 Did Sunny's LAST reply ask the customer to confirm a cancel?
def last_bot_asked_to_cancel(state):
    bot_msgs = [m["content"].lower() for m in state["messages"]
                if isinstance(m, dict) and m.get("role") == "assistant" and m.get("content")]
    return bool(bot_msgs) and "sure" in bot_msgs[-1] and "cancel" in bot_msgs[-1]

# 🔒 Cancel ONLY after the customer was asked first
def guarded_cancel(state, order_id):
    oid = str(order_id)
    order = ORDERS.get(oid)
    if order is None or order["status"] != "Packing":
        return cancel_order(oid)          # can't be cancelled anyway → no question needed
    if last_bot_asked_to_cancel(state):
        return cancel_order(oid)          # ✅ customer already got the question
    return {"error": "NOT cancelled yet. First tell the customer the order is still being "
                     "packed and ask: 'Are you sure you want to cancel?'"}

# 🙋 Manager hand: save a ticket to the file
def save_ticket(ticket):
    try:
        with open("tickets.json", encoding="utf-8") as f:
            tickets = json.load(f)
    except FileNotFoundError:
        tickets = []
    ticket["ticket_id"] = "T" + str(len(tickets) + 1)
    tickets.append(ticket)
    with open("tickets.json", "w", encoding="utf-8") as f:
        json.dump(tickets, f, indent=2, ensure_ascii=False)
    return ticket["ticket_id"]

def call_manager(state, reason, summary):
    ticket = {
        "reason": reason,
        "summary": summary,
        "last_messages": [m for m in state["messages"][-6:]
                          if isinstance(m, dict) and m.get("role") in ["user", "assistant"]],
    }
    ticket_id = save_ticket(ticket)
    state["handed_off"] = True
    state["handoff_reason"] = reason
    return {"ticket_id": ticket_id,
            "message": "A team member will contact you within 2 hours."}

# 🔐 Hide private info before writing to the diary
def mask_private(text):
    text = re.sub(r"\b\d{10}\b", "[PHONE]", text)        # 10-digit phone numbers
    text = re.sub(r"\S+@\S+\.\S+", "[EMAIL]", text)      # emails
    return text

# 📜 Write one line in the diary for each customer message
def log_turn(state, question, answer, seconds, was_handed_off):
    if not LOGGING:
        return
    record = {
        "time": datetime.datetime.now().isoformat(timespec="seconds"),
        "session": state["session_id"],
        "turn": state["turn"],
        "question": mask_private(question),
        "search": state.get("last_search"),
        "pages": [p.split(":")[0] for p in state.get("last_pages", [])],   # just page names
        "trace": state.get("trace", []),
        "answer": mask_private(answer),
        "new_handoff": state["handed_off"] and not was_handed_off,
        "handoff_reason": state.get("handoff_reason"),
        "seconds": round(seconds, 1),
        "timings": state.get("timings", {}),
    }
    with open(LOG_FILE, "a", encoding="utf-8") as f:          # "a" = add at the end
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

# 🕵️ Did the CUSTOMER really say this order number?
def customer_said(state, order_id):
    user_text = " ".join(m["content"] for m in state["messages"]
                         if isinstance(m, dict) and m.get("role") == "user")
    return str(order_id) in user_text

# 📄 Instruction sheets
def tool(name, description, params):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": params, "required": list(params)},
    }}

ORDER_ID = {"order_id": {"type": "string", "description": "The order number, like 1001"}}

TOOLS = [
    tool("get_order_status",
         "Get the current status and delivery date of a customer's order.", ORDER_ID),
    tool("cancel_order",
         "Cancel a customer's order. Only works if the order is still being packed. "
         "Use this ONLY when the customer clearly asks to cancel.", ORDER_ID),
    tool("call_manager",
         "Hand the conversation to a human team member. Use when the customer is angry, "
         "asks for a human, has a problem you cannot solve, or mentions refunds over "
         "Rs 5000, fraud, or legal action.",
         {"reason": {"type": "string", "description": "Short reason, like 'angry customer'"},
          "summary": {"type": "string", "description": "One-sentence summary of the problem"}}),
]

RULE_CARD = """You are Sunny, a friendly support assistant for Sunny Shoes.
Be polite and short.
Never use placeholders like [Customer's Name]. If you don't know the customer's name, don't use one.

## Shop facts
- We sell ONLY shoes (sports shoes, sandals, formal shoes). We do NOT sell bags, clothes, or anything else.
- We are an online-only shop. We have NO physical stores in any city.
- If a customer asks about a product or place not listed here, say we don't have it.
- If the customer asks for something unrelated to shoes (like jokes, weather,
  or general knowledge), politely say you can only help with Sunny Shoes questions.

## Answering shop questions
- For shop questions (delivery, returns, refunds, sizes, payment, warranty, gift cards),
  answer ONLY using the notebook pages.
- Always include the important conditions: time limits (like number of days), fees, and requirements.
- If the answer is not in the pages or in these rules, say "Let me connect you to our team."

## Orders
- When a customer asks WHERE their order is or its STATUS, use get_order_status.
  If they did not give an order number, ask for it.
- If a question could be about a policy AND about their own order (refunds, returns,
  exchanges, delivery), do BOTH: first explain the policy from the notebook pages
  (including time limits), then ask for the order number if you need it.
  Example: "Is exchange possible?" -> explain the exchange rule from the Sizes page,
  then ask for their order number to start the exchange.
- Never guess order details.
- When a customer wants to cancel, first ask "Are you sure?" and only use cancel_order after they say yes.

## When to call the manager (use call_manager)
- The customer is angry, upset, or frustrated
- The customer has waited too long or says nobody is helping them
  (example: "I've waited 2 weeks and no one replies" -> call the manager)
- The customer asks for a human, manager, or real person
- You cannot solve the problem
- Refunds over Rs 5000, fraud, or legal threats
After calling the manager, tell the customer their ticket number."""

# 🚨 Safety net
DANGER_WORDS = ["manager", "human", "real person", "complaint", "fraud",
                "cheat", "consumer court", "lawyer", "police", "worst"]

def needs_manager(text):
    return any(word in text.lower() for word in DANGER_WORDS)
    
# 🎯 One job only: detect upset customers
def is_upset(text):
    r = client.chat.completions.create(
        model=HELPER_MODEL,
        messages=[
            {"role": "system", "content": """You detect upset customers. Reply with only YES or NO.
Normal requests are NOT upset, even if they are short, direct, or in Hinglish.

Examples:
"Where is my order 1005?" -> NO
"Mujhe apna order cancel karwana hai" -> NO
"I want to return these shoes" -> NO
"Size exchange ho sakta hai?" -> NO
"I've been waiting forever and nobody replies" -> YES
"Bahut bekar service hai, koi jawab nahi deta" -> YES
"This is unacceptable!" -> YES"""},
            {"role": "user", "content": f"Message: {text}"},
        ],
        temperature=0,
        max_tokens=3,
    )
    return "YES" in r.choices[0].message.content.upper()
    
# 🕵️ Catch the brain writing a tool call as plain text
def looks_like_fake_tool(text):
    t = text.strip()
    return t.startswith("{") and '"name"' in t

# 📝 A fresh notepad for each new customer
def new_state():
    return {
        "messages": [{"role": "system", "content": RULE_CARD}],
        "handed_off": False,
        "dont_know": 0,          # 🤷 homework #3 counter
        "session_id": uuid.uuid4().hex[:8],   # 🆔 like "a3f9c21b"
        "turn": 0,                            # 🔢 message number in this chat
    }
    
# 🧠 Ask the brain with a FRESH rule card + found pages
def ask_brain(state, pages):
    system = RULE_CARD
    if pages:
        system += (
            "\n\nNotebook pages (use these to answer shop questions):\n\n"
            + "\n\n".join(pages)
            + "\n\nIMPORTANT: If these pages answer the customer's question, "
              "explain the answer from the pages FIRST, including time limits "
              "(like number of days). Only after that, ask for an order number if needed."
        )
    return client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": system}] + recent_messages(state),
        tools=TOOLS,
        temperature=0,
        max_tokens=300,
    )
    
# 🔒 Remove placeholders like [Customer] or [Customer's Name]
def remove_placeholders(text):
    return re.sub(r",?\s*\[[^\]]*\]", "", text)

# ⏱️ Run a function and record how long it took
def timed(state, label, fn, *args, **kwargs):
    t = time.time()
    result = fn(*args, **kwargs)
    state.setdefault("timings", {})[label] = state.get("timings", {}).get(label, 0) + round(time.time() - t, 1)
    return result

# 🧠 THE BRAIN: question in, answer out
def _reply(question, state):
    if state["handed_off"]:
        return "You're connected to our team. They'll reply soon! 🙏"

    messages = state["messages"]
    messages.append({"role": "user", "content": question})

    # 🚨 Safety net first
    reason = None
    if needs_manager(question):
        reason = "Safety net: danger word"
    elif timed(state, "upset", is_upset, question):
        reason = "Upset detector"

    if reason:
        result = call_manager(state, reason, question)
        answer = (f"I'm connecting you to our team right away. "
                  f"Your ticket number is {result['ticket_id']}. {result['message']}")
        messages.append({"role": "assistant", "content": answer})
        return answer
    
    # 📒 Search the notebook
    # pages = search(search_text(state))
    search_question = timed(state, "rewrite", rewrite_for_search, state)
    if search_question.upper().strip(" .") == "NONE":
        # pages = []                                   # 🚪 escape door: no search needed
        # 🛡️ Rewriter says "not a shop question". Double-check with the original message.
        pages = timed(state, "search", search, question)
    else:
        pages = timed(state, "search", search, search_question)
    state["last_pages"] = pages          # 👀 saved so tests can check it
    state["last_search"] = search_question     # 👀 so you can see what was searched
    
    hands = {
        "get_order_status": get_order_status,
        "cancel_order": lambda **args: guarded_cancel(state, **args),
        "call_manager": lambda **args: call_manager(state, **args),
    }

    response = timed(state, "brain", ask_brain, state, pages)
    msg = response.choices[0].message
    steps = 0
    state["trace"] = []                         # 👀 a diary of what the agent did

    while msg.tool_calls:                       # 🔁 THE AGENT LOOP
        steps += 1
        if steps > MAX_STEPS:                   # 🛑 too many rounds: stop and get help
            result = call_manager(state, "Agent loop hit step limit", question)
            answer = (f"This needs a closer look. I've created ticket {result['ticket_id']}. "
                      f"{result['message']}")
            messages.append({"role": "assistant", "content": answer})
            return answer

        messages.append(msg.model_dump(exclude_none=True))
        for call in msg.tool_calls:
            hand = hands.get(call.function.name)
            try:
                args = json.loads(call.function.arguments)
                if "order_id" in args and not customer_said(state, args["order_id"]):
                    result = {"error": "The customer has not given an order number. Ask them for it."}
                elif hand:
                    result = hand(**args)
                else:
                    result = {"error": "Unknown tool"}
            except Exception as e:
                result = {"error": f"Tool failed: {e}"}

            state["trace"].append(f"Step {steps}: {call.function.name}({args}) → {result}")
            messages.append({"role": "tool", "tool_call_id": call.id,
                             "content": json.dumps(result)})

        response = timed(state, "brain", ask_brain, state, pages)     # 🧠 think again with the new results
        msg = response.choices[0].message

    answer = msg.content or ""
    if not answer or looks_like_fake_tool(answer):
        answer = "I'm not sure about that. Let me connect you to our team."
    answer = remove_placeholders(answer)
    messages.append({"role": "assistant", "content": answer})

    # 🤷 Homework #3: two "I don't know"s → call the manager
    if "connect you to our team" in answer.lower() and not state["handed_off"]:
        state["dont_know"] += 1
        if state["dont_know"] >= 2:
            result = call_manager(state, "Bot could not answer twice", question)
            answer += f"\n\nI've created ticket {result['ticket_id']} for you. {result['message']}"

    return answer

# 🎁 The wrapper: prepare → run Sunny → write the diary
def reply(question, state):
    state["turn"] = state.get("turn", 0) + 1
    state.setdefault("session_id", uuid.uuid4().hex[:8])
    state["last_pages"] = []             # 🧹 clear last turn's info
    state["last_search"] = None
    state["trace"] = []
    state["timings"] = {}
    was_handed_off = state["handed_off"]

    start = time.time()
    answer = _reply(question, state)     # 🧠 the real work
    log_turn(state, question, answer, time.time() - start, was_handed_off)
    return answer