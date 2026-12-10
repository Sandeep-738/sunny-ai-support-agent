import json
from collections import defaultdict

with open("chat_logs.jsonl", encoding="utf-8") as f:
    rows = [json.loads(line) for line in f if line.strip()]

sessions = defaultdict(list)
for r in rows:
    sessions[r["session"]].append(r)

# 🚩 What counts as a "struggle"?
def flags(r):
    found = []
    answer = r["answer"].lower()
    if r.get("new_handoff"):
        found.append(f"🙋 handoff: {r.get('handoff_reason')}")
    if "connect you to our team" in answer:
        found.append("🤷 didn't know")
    if "not sure about that" in answer:
        found.append("💥 fallback answer")
    if r["search"] and r["search"].upper().strip(" .") != "NONE" and not r["pages"]:
        found.append("📒 shop question, but no page found")
    if len(r["trace"]) >= 3:
        found.append(f"🔁 many tool calls ({len(r['trace'])})")
    if r["seconds"] > 60:
        found.append(f"🐢 slow ({r['seconds']}s)")
    return found

# 📊 Summary
flagged = [(r, flags(r)) for r in rows if flags(r)]
print(f"📊 {len(rows)} messages in {len(sessions)} chats")
print(f"   🙋 handoffs:   {sum(1 for r in rows if r.get('new_handoff'))}")
print(f"   🤷 didn't know: {sum(1 for r in rows if 'connect you to our team' in r['answer'].lower())}")
print(f"   🐢 avg time:    {sum(r['seconds'] for r in rows) / max(len(rows), 1):.1f}s")
print(f"   🚩 flagged:     {len(flagged)}\n")

# 🚩 Show each struggle, with a ready-made test template
for r, found in flagged:
    print("=" * 60)
    print(f"🚩 {', '.join(found)}")
    print(f"🧑 {r['question']}")
    print(f"🔍 search: {r['search']}  📒 pages: {r['pages']}")
    for step in r["trace"]:
        print(f"✋ {step}")
    print(f"🌞 {r['answer'][:200]}")

    turns = [x["question"] for x in sessions[r["session"]] if x["turn"] <= r["turn"]]
    template = {"name": f"LOG: {r['question'][:30]}", "turns": turns, "any_of": ["TODO"]}
    print("🧪 Test template:", json.dumps(template, ensure_ascii=False))