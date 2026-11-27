from openai import OpenAI

# Point to Ollama on YOUR computer (not OpenAI's servers)
client = OpenAI(
    base_url="http://localhost:11434/v1",
    api_key="ollama"  # fake key, Ollama doesn't check it
)

response = client.chat.completions.create(
    model="llama3.2",
    messages=[
        {"role": "user", "content": "Hi! Where is my order?"}
    ]
)

print(response.choices[0].message.content)
