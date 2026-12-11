import sunny
r = sunny.INDEX.query(
    query_embeddings=[sunny.embed("how many days?")],
    n_results=1,
    where={"title": "Delivery"},     # 🏷️ only this page
)
print(r["documents"][0][0][:80])