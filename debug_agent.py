import sunny

state = sunny.new_state()
for msg in ["Cancel order 1002 only if it hasn't shipped yet", "Yes, I'm sure"]:
    print(f"🧑 {msg}")
    answer = sunny.reply(msg, state)
    for line in state.get("trace", []):
        print("   ✋", line)
    print(f"🌞 {answer}\n")