from openai import OpenAI

client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")

RULE_CARD = """
You are Sunny, a friendly support assistant for Sunny Shoes.
Shop facts: Delivery takes 3-5 days. Free returns within 30 days if unworn.
Rules: Be polite and short. Only talk about Sunny Shoes.
If you don't know, say "Let me connect you to our team." Never make things up.
"""

# 📝 The notepad starts with just the rule card
messages = [{"role": "system", "content": RULE_CARD}]

print("Sunny is ready! Type 'bye' to stop.\n")

while True:                                    # 🔁 keep chatting
    question = input("Customer: ")
    if question.lower() == "bye":
        break

    messages.append({"role": "user", "content": question})        # 1️⃣ write question

    response = client.chat.completions.create(
        model="llama3.2",
        messages=messages,                                         # 2️⃣ send whole notepad
    )
    answer = response.choices[0].message.content

    messages.append({"role": "assistant", "content": answer})     # 3️⃣ write answer
    print("Sunny:", answer, "\n")
    
    # keep the rule card + last 10 messages
    messages = [messages[0]] + messages[1:][-5:]
    
    print("\n--- NOTEPAD ---")
    for m in messages:
        print(f"[{m['role']}] {m['content'][:60]}")
    print("---------------\n")
    
print(messages)
