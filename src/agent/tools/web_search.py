from ddgs import DDGS
from langchain_core.tools import tool

@tool
def web_search(query: str) -> str:
    """
    Search the web for up-to-date information on a given query.
    Use this tool when you need current information that may not be in your training data,
    such as recent news, current events, or specific facts.
    """
    try:
        # Instantiate DDGS without custom headers (library provides its own)
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=5))
        
        # If no results, try a simplified query (remove "current" etc.)
        if not results:
            simplified = query.replace("current", "").replace("latest", "").strip()
            if simplified and simplified != query:
                with DDGS() as ddgs:
                    results = list(ddgs.text(simplified, max_results=5))
        
        if not results:
            return "No results found. This could be due to network issues or the search engine blocking the request. Try a different query."
        
        # Format the results
        formatted = "\n\n".join(
            f"Title: {r.get('title', 'N/A')}\nLink: {r.get('href', 'N/A')}\nSnippet: {r.get('body', 'N/A')}"
            for r in results
        )
        return f"Search results for '{query}':\n\n{formatted}"
    except Exception as e:
        return f"Web search failed: {str(e)}. Check your internet connection and the ddgs library installation."