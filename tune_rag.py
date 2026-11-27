import sunny

questions = [
    "Can I get my money back?",      # should match Returns
    "Do you take UPI?",              # should match Payment
    "My sole broke after 2 months",  # should match Warranty
    "Hi!",                           # should match NOTHING
    "Tell me a joke",                # should match NOTHING
    "Paisa wapas milega?",                 # Hinglish: money back → Returns
    "UPI se payment ho jayega?",           # Hinglish: UPI → Payment
    "shoe too small what do",              # messy English → Sizes
    "Do you sell gift vouchers?",          # different word → Gift cards
    "Thanks, bye!",                        # should match NOTHING
    "What's the weather today?",           # should match NOTHING
    "Card se pay kar sakte hai?" # Can I pay by card?
]

for q in questions:
    state = sunny.new_state()
    state["messages"].append({"role": "user", "content": q})
    rewritten = sunny.rewrite_for_search(state)
    if rewritten.upper().strip(" .") == "NONE":
        print(f"{q:30} → NONE 🚪 (no search)")
        continue

    qv = sunny.embed(rewritten)
    scores = sorted(
        ((round(sunny.closeness(qv, loc), 2), page[:25]) for loc, page in
         zip(sunny.PAGE_LOCATIONS, sunny.PAGES)),
        reverse=True,
    )
    print(f"{q:30} → {rewritten:40} → {scores[:2]}")
