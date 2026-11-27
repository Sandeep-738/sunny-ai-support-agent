import math
from openai import OpenAI

client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")

# 📒 1. Read the notebook and cut it into pages
with open("knowledge.txt", encoding="utf-8") as f:
    pages = [p.strip() for p in f.read().split("\n\n") if p.strip()]

# 🗺️ 2. Turn text into a map location (list of numbers)
def embed(text):
    result = client.embeddings.create(model="nomic-embed-text", input=text)
    return result.data[0].embedding

# 📏 3. Measure how close two locations are (1.0 = same meaning)
def closeness(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    size_a = math.sqrt(sum(x * x for x in a))
    size_b = math.sqrt(sum(y * y for y in b))
    return dot / (size_a * size_b)

# Give every page its map location ONCE, at the start
print("Reading the notebook...")
page_locations = [embed(p) for p in pages]

# 🔍 4. Find the pages closest to the question
def search(question, top_k=2):
    q = embed(question)
    scores = [closeness(q, loc) for loc in page_locations]
    best = sorted(range(len(pages)), key=lambda i: scores[i], reverse=True)[:top_k]
    return [pages[i] for i in best]

RULE_CARD = """You are Sunny, a friendly support assistant for Sunny Shoes.
Be polite and short. Answer ONLY using the notebook pages below.
If the answer is not in the pages, say "Let me connect you to our team."
Never make things up."""

history = []
print("Sunny is ready! Type 'bye' to stop.\n")

while True:
    question = input("Customer: ")
    if question.lower() == "bye":
        break

    found = search(question)                                   # R: Retrieve
    print("📒 Pages found:", [p[:30] for p in found])          # peek!

    system = RULE_CARD + "\n\nNotebook pages:\n" + "\n\n".join(found)   # A: Augment
    history.append({"role": "user", "content": question})

    response = client.chat.completions.create(                 # G: Generate
        model="llama3.2",
        messages=[{"role": "system", "content": system}] + history[-10:],
    )
    answer = response.choices[0].message.content
    history.append({"role": "assistant", "content": answer})
    print("Sunny:", answer, "\n")
