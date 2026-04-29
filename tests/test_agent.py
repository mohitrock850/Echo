import pytest
from langchain_core.messages import SystemMessage, HumanMessage
from src.agent.llm import llm
from src.agent.system_prompt import SYSTEM_PROMPT
from src.utils.logger import logger

def test_voice_only_compliance():
    """
    Tests that the AI obeys the voice-only prompt by asking a question 
    that normally forces an LLM to output a bulleted list.
    """
    # Removed emoji to prevent Windows charmap encoding errors
    logger.info("Running Test: Voice Only Compliance")
    
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content="What are the top 3 benefits of exercise? List them out.")
    ]
    
    logger.debug("Sending trick prompt to Ollama to test formatting constraints...")
    response = llm.invoke(messages)
    output = response.content
    
    logger.info(f"Test AI Output: {output}")
    print(f"\nAI Output: {output}")
    
    # The test assertions
    assert "*" not in output, "AI used markdown asterisks"
    assert "1." not in output, "AI used a numbered list"
    
    # Smarter check: looks for actual bullet points instead of compound words like 'feel-good'
    assert "\n- " not in output, "AI used bullet points"
    if output.startswith("- "):
        pytest.fail("AI used bullet points at the start of the response")
        
    assert len(output) > 0, "AI returned an empty string"
    
    logger.info("Test Passed: No markdown or lists detected.")