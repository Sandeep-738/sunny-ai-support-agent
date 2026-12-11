# 🌞 Sunny — AI Customer Support Agent

An AI customer support agent for an online shoe shop, built from scratch with a **local LLM**, **RAG**, **tool calling**, an **agent loop**, **human handoff**, and an **automated evaluation suite**.

Sunny answers questions from the shop's help pages, checks and cancels orders, understands **English, Hindi and Hinglish**, and hands the conversation to a human when a customer is upset or the problem is out of its depth.

> Runs 100% locally with [Ollama](https://ollama.com) — no API key, no cost. The code uses the OpenAI-compatible API, so switching to a hosted model is a one-line change.

<!-- 📸 Add a screenshot or GIF of the chat window here -->
<!-- ![Sunny demo](docs/demo.gif) -->

---

## ✨ Features

| Feature | How it works |
|---|---|
| 📒 **RAG over help pages** | `nomic-embed-text` embeddings stored in a persistent Chroma index, cosine similarity with a tuned relevance threshold, auto-rebuild when pages change |
| 🌏 **Hinglish support** | An LLM query rewriter turns any message into a clear English search question before retrieval |
| ✋ **Tool calling** | `get_order_status`, `cancel_order`, `call_manager` |
| 🔁 **Agent loop** | Think → act → observe → repeat, with a hard step limit |
| 🙋 **Human handoff** | Three layers: danger-word safety net, a dedicated upset detector, and the main model's own judgment |
| 🔒 **Code guards** | Blocks invented order numbers, enforces "Are you sure?" before cancelling, strips placeholder text, catches fake tool calls |
| 📜 **Logging** | Every turn logged as JSONL with search query, pages, tool trace and per-step timings; private data masked |
| 📊 **Evals** | 30 behavior tests, direct tests for each guard, LLM-as-a-judge, and pass-rate runs for flaky behavior |

---

## 🏗️ Architecture

```mermaid
flowchart TD
    A[Customer message] --> B{Danger words?}
    B -- yes --> H[Create ticket and hand off to a human]
    B -- no --> C{Upset detector<br/>qwen2.5:3b}
    C -- yes --> H
    C -- no --> D[Query rewriter<br/>Hinglish to English]
    D --> E[Embedding search<br/>nomic-embed-text]
    E --> F[Main model qwen2.5:7b<br/>rule card + retrieved pages + recent history]
    F -- tool call --> G[Tools behind code guards]
    G -- result --> F
    F -- too many steps --> H
    F --> I[Answer + output cleanup]
    I --> L[(JSONL conversation log)]
```

**Design principle:** *prompts are requests, code is guarantees.* Anything that must never go wrong (cancelling without confirmation, acting on an order number the customer never gave, infinite loops) is enforced in code, not left to the model.

---

## 📊 Evaluation journey

Every change was measured against the test suite before it was kept.

| Stage | Score | What changed |
|---|---|---|
| Baseline, `llama3.2` (3B) | 8/13 (61%) | Invented tools and order numbers, claimed to cancel a shipped order, fell for prompt injection |
| Switched to `qwen2.5:7b` | 12/13 (92%) | Model comparison decided by test scores, not impressions |
| Code guards + upset detector | 16/16 (100%) | Fake order IDs blocked in code; frustrated customers reliably handed off |
| RAG + query rewriting | 23/23 (100%) | Hinglish questions retrieve the same pages as English ones |
| Agent loop + cancel guard | 26/26 (100%) | Multi-step tool use with a step limit and enforced confirmation |
| Tests added from real chat logs | 29/30 | 1 documented known issue (see below) |

**Latency (CPU only):** average response time went from **~72s to roughly 7–30s** after profiling each step. The fixes: removing accidental duplicate model calls, trimming conversation history, and capping output length.

---

## 🧠 Lessons learned

Real problems found while building this, and how they were fixed:

- **The model invents things it doesn't know.** It promised a size 12 and made up discount offers. Telling it "don't make things up" wasn't enough; adding the missing facts to the help pages was.
- **Context overflow fails silently.** In long chats, the 4096-token context cut off the start of the prompt, which is where the rules live. Trimming history (at a safe boundary that keeps tool calls and results together) fixed both speed and "forgetting".
- **Examples beat rules.** A prompt example that showed the bot asking for an order number made it ask for one everywhere, even when the customer had already given it. Contrasting examples helped; in the end, the simpler prompt won.
- **Rules can conflict, and placement matters.** A pasted-in rule split another rule in two and changed its meaning. Reorganizing the prompt into sections fixed it, and putting key instructions next to the retrieved pages helped with "lost in the middle".
- **A passing test doesn't prove the safety code runs.** A placeholder filter sat inside the wrong `if` block. Each guard now has its own direct test.
- **Test outcomes, not steps.** The agent skipped a status check because the cancel tool already checks status. The test was over-specified, not the agent.
- **Bisect one change at a time.** A regression after several changes was found by reverting them one by one, not by guessing.
- **Measure before optimizing.** Per-step timings showed the helper models took ~1–3s and the main model ~90% of the time, which ruled out an optimization that looked promising.
- **Every flag isn't a bug.** The log reviewer surfaces candidates; deciding what the right answer is stays a human job.

---

## ⚠️ Known issues and limitations

- **Two questions in one message:** the 7B model often answers only the first. Tracked as a known-issue test; to be rechecked after a model upgrade.
- **Speed:** on CPU, answers that use a tool take ~30s. A GPU or a hosted API would bring this to a few seconds.
- **Confirmation check:** the cancel guard verifies the bot *asked* "Are you sure?", but the model still judges whether the reply means yes.
- **Order ownership:** the order-number guard checks the customer typed the number, not that the order belongs to them.
- **Demo data:** orders live in a Python dict and tickets in a JSON file; not suitable for multiple processes.

---

## 🚀 Getting started

**1. Install Ollama and pull the models**

```bash
ollama pull qwen2.5:7b
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
```

**2. Install Python dependencies**

```bash
pip install -r requirements.txt
```

**3. Run the chat app**

```bash
streamlit run app.py
```

Open http://localhost:8501 and try: *"Where is order 1002?"*, *"Paisa wapas milega?"*, or *"Cancel order 1002 only if it hasn't shipped yet"*.

---

## 🧪 Running the tests

```bash
python test_sunny.py                                  # full suite
python test_sunny.py "RAG: refund" "Mera Order Kahan hai"   # selected tests only
```

Set `REPEAT` in `test_sunny.py` to run each test several times and report pass rates (`✅ 3/3`, `🟡 FLAKY 2/3`, `❌ 0/3`).

Test checks include: required and forbidden phrases, required and forbidden tools, retrieved pages, handoff decisions, final order state, and LLM-as-a-judge rules.

---

## 🔁 Improving from real conversations

```bash
python review_logs.py
```

Summarizes logged chats (handoffs, "didn't know" answers, slow turns, shop questions with no page found), shows the full debug context for each flagged turn, and prints a ready-to-edit test template. Real failures become new tests.

---

## 📁 Project structure

```
sunny.py          # The agent: rules, RAG, tools, guards, agent loop, logging
app.py            # Streamlit chat UI
knowledge.txt     # Help pages (one page per blank-line-separated block)
knowledge_index.py  # Builds and loads the Chroma vector index (auto-rebuilds when knowledge.txt changes)
test_sunny.py     # Evaluation suite
review_logs.py    # Finds struggles in chat_logs.jsonl and suggests tests
tune_rag.py       # Prints retrieval scores to tune the relevance threshold
debug_agent.py    # Replays a conversation and prints the tool trace
debug_one.py      # Replays a test's turns with search, pages, trace and timings
lessons/            # Step-by-step files showing how Sunny was built
```

`chat_logs.jsonl` and `tickets.json` contain customer data and are git-ignored.

---

## 📚 Learning path

The `lessons/` folder shows how Sunny was built step by step:
a basic model call → rule card → memory → RAG → tools → human handoff → agent loop.

---

## 🗺️ Roadmap

- [x] Chroma vector database for larger knowledge bases
- [ ] FastAPI backend so any channel (web, WhatsApp, mobile) can use the same agent
- [ ] SQLite for orders and tickets
- [ ] Hosted model option for production-level speed
- [ ] Order ownership checks

---

## 👤 Author

**Sandeep Singh** — software engineer transitioning into AI engineering.
<!-- Add your LinkedIn / GitHub links here -->
