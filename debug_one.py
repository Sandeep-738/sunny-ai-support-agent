import sunny
sunny.LOGGING = False

# 👇 Copy the EXACT "turns" list from your "Mera Order Kahan hai" test
turns = ["Can I get my money back?"]

state = sunny.new_state()
for q in turns:
    answer = sunny.reply(q, state)
    print(f"\n🧑 {q}")
    print("   🔍 search:", state.get("last_search"))
    print("   📒 pages: ", [p[:25] for p in state.get("last_pages", [])])
    print("   ✋ trace: ", state.get("trace"))
    print("   ⏱️ times: ", state.get("timings"))
    print("   🌞 answer:", answer)