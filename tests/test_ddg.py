from duckduckgo_search import DDGS

with DDGS() as ddgs:
    results = list(ddgs.text("current president of India", max_results=5))
    print(results)