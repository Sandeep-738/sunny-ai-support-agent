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

# 🗂️ A list of all hands, by name
HANDS = {"get_order_status": get_order_status, "cancel_order": cancel_order}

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
}]

RULE_CARD = """You are Sunny, a friendly support assistant for Sunny Shoes.
Be polite and short.
When a customer asks about their order, use the get_order_status tool.
When a customer wants to cancel, first ask "Are you sure?" and only use cancel_order after they say yes.
If they did not give an order number, ask for it. Never guess order details."""

messages = [{"role": "system", "content": RULE_CARD}]
print("Sunny is ready! Type 'bye' to stop.\n")

while True:
    question = input("Customer: ")
    if question.lower() == "bye":
        break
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
