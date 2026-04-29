from src.memory.vector_db import save_memory, retrieve_relevant_memories
from src.utils.logger import logger

def run_memory_test():
    logger.info("[Test] Starting Vector Database Memory Test...")

    # 1. Save some completely different facts about the user
    logger.info("[Test] Saving facts to ChromaDB...")
    save_memory("I am severely allergic to shellfish and peanuts.")
    save_memory("My favorite hobby is playing the acoustic guitar.")
    save_memory("I am currently trying to learn conversational Spanish.")

    # 2. Test Retrieval (Scenario A: Food)
    query_1 = "Can you recommend a good restaurant for dinner tonight?"
    logger.info(f"[Test] Testing context match for: '{query_1}'")
    result_1 = retrieve_relevant_memories(query_1)
    logger.info(f"[Result] AI remembered: {result_1}")

    # 3. Test Retrieval (Scenario B: Free Time)
    query_2 = "I have a few hours of free time this weekend, what should I do?"
    logger.info(f"[Test] Testing context match for: '{query_2}'")
    result_2 = retrieve_relevant_memories(query_2)
    logger.info(f"[Result] AI remembered: {result_2}")

    logger.info("[Test] Memory Test Complete!")

if __name__ == "__main__":
    run_memory_test()