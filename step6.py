import json
from openai import OpenAI

client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")

# 🏪 Our pretend shop database
ORDERS = {
    "1001": {"status": "Shipped", "delivery_date": "Nov 27"},
    "1002": {"status": "Packing", "delivery_date": "Nov 29"},
    "1003": {"status": "Delivered", "delivery_date": "Nov 20"},
}

# ✋ 1. The real hand: a normal Python function
def get_order_status(order_id):
    order = ORDERS.get(str(order_id))     # str() because the brain might send a number
    if order is None:
        return {"error": "Order not found"}
    return order
    
def cancel_order(order_id):
    order = ORDERS.get(str(order_id))
    
    if order is None:                                    # Bug 3 fix
        return {"error": "Order not found"}
    
    if order["status"] == "Packing":
        order["status"] = "Cancelled"                    # Bug 2 fix: really cancel it
        return {"success": f"Order {order_id} has been cancelled"}
        
    if order["status"] in ["Shipped", "Delivered"]:      # Bug 1 fix
        return {"error": "Too late to cancel, order already " + order["status"]}
        
    return {"error": "Order is already " + order["status"]}   # Bug 4 fix

# 🙋 The manager hand: create a ticket for a human
def call_manager(reason, summary):
    ticket = {
        "ticket_id": "T" + str(len(TICKETS) + 1),
        "reason": reason,
        "summary": summary,
        "last_messages": [                       # so the human doesn't ask again
            m for m in messages[-6:] if isinstance(m, dict) and m.get("role") in ["user", "assistant"]
        ],
    }
    TICKETS.append(ticket)
    with open("tickets.json", "w", encoding="utf-8") as f:
        json.dump(TICKETS, f, indent=2, ensure_ascii=False)

    global handed_off
    handed_off = True                            # 🤫 bot stops talking after this

    return {"ticket_id": ticket["ticket_id"],
            "message": "A team member will contact the customer within 2 hours."}

TICKETS = []
handed_off = False

# 🗂️ A list of all hands, by name
HANDS = {
    "get_order_status": get_order_status,
    "cancel_order": cancel_order,
    "call_manager": call_manager
}

# 📄 2. The instruction sheet that tells the brain this hand exists
TOOLS = [{
    "type": "function",
    "function": {
        "name": "get_order_status",
        "description": "Get the current status and delivery date of a customer's order.",
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "The order number, like 1001"}
            },
            "required": ["order_id"],
        },
    },
}, {
    "type": "function",
    "function": {
        "name": "cancel_order",
        "description": "Cancel a customer's order. Only works if the order is still being packed. Use this ONLY when the customer clearly asks to cancel.",
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "The order number, like 1001"}
            },
            "required": ["order_id"],
        },
    },
},{
    "type": "function",
    "function": {
        "name": "call_manager",
        "description": "Hand the conversation to a human team member. Use when the customer is angry, asks for a human, has a problem you cannot solve, or mentions refunds over Rs 5000, fraud, or legal action.",
        "parameters": {
            "type": "object",
            "properties": {
                "reason": {"type": "string", "description": "Short reason, like 'angry customer' or 'asked for human'"},
                "summary": {"type": "string", "description": "One-sentence summary of the customer's problem"},
            },
            "required": ["reason", "summary"],
        },
    },
}]

RULE_CARD = """You are Sunny, a friendly support assistant for Sunny Shoes.
Be polite and short.
When a customer asks about their order, use the get_order_status tool.
If they did not give an order number, ask for it. Never guess order details.
When a customer wants to cancel, first ask "Are you sure?" and only use cancel_order after they say yes.

When to call the manager (use call_manager):
- The customer is angry or upset
- The customer asks for a human, manager, or real person
- You cannot solve the problem
- Refunds over Rs 5000, fraud, or legal threats
After calling the manager, tell the customer their ticket number and that a team member will contact them soon."""

DANGER_WORDS = ["manager", "human", "real person", "complaint", "fraud",
                "cheat", "consumer court", "lawyer", "police", "worst"]

def needs_manager(text):
    text = text.lower()
    return any(word in text for word in DANGER_WORDS)

messages = [{"role": "system", "content": RULE_CARD}]
print("Sunny is ready! Type 'bye' to stop.\n")

while True:
    question = input("Customer: ")
    if question.lower() == "bye":
        break

    # 🤫 Already handed off? The bot stays quiet.
    if handed_off:
        print("Sunny: You're connected to our team. They'll reply soon! 🙏\n")
        continue

    # 🚨 Safety net: check BEFORE asking the brain
    if needs_manager(question):
        messages.append({"role": "user", "content": question})
        result = call_manager(reason="Safety net: danger word found", summary=question)
        print("🚨 Safety net triggered!")
        print(f"Sunny: I'm connecting you to our team right away. "
              f"Your ticket number is {result['ticket_id']}. {result['message']}\n")
        continue
    messages.append({"role": "user", "content": question})

    # 🧠 3. Ask the brain (and show it the list of hands)
    response = client.chat.completions.create(
        model="llama3.2", messages=messages, tools=TOOLS
    )
    msg = response.choices[0].message

    # 🙋 4. Did the brain ask to use a hand?
    if msg.tool_calls:
        messages.append(msg.model_dump(exclude_none=True))   # write the request in the notepad
        for call in msg.tool_calls:
            name = call.function.name
            args = json.loads(call.function.arguments)
            print(f"✋ Using hand: {name}({args})")          # peek!

            result = HANDS[name](**args)                     # 💻 our code does the work
            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": json.dumps(result),
            })

        # 🧠 5. Ask the brain again, now with the result
        response = client.chat.completions.create(
            model="llama3.2", messages=messages, tools=TOOLS
        )
        msg = response.choices[0].message

    answer = msg.content
    messages.append({"role": "assistant", "content": answer})
    print("Sunny:", answer, "\n")
