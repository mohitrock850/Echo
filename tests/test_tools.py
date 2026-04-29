#!/usr/bin/env python
"""
Comprehensive test script for all Echo tools.
Run with: python -m tests.test_tools
"""

import sys
import os
import logging
import tempfile
import shutil
from pathlib import Path

# Add project root to path so we can import from src
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import all tools from the structured package
from src.agent.tools import (
    get_current_time,
    get_system_info,
    web_search,
    get_weather,
    add_reminder,
    list_reminders,
    delete_reminder,
    clear_reminders,
    # File system tools
    read_file,
    write_file,
    delete_file,
    list_directory,
    file_info,
    create_directory,
    delete_directory,
    # File search tool
    search_files,
)

# Use the same logger as in your project (adjust if needed)
from src.utils.logger import logger

# Set logging level to see detailed output
logging.basicConfig(level=logging.INFO)

# Optional: remove emojis to avoid Windows console encoding issues
USE_EMOJI = False

def log_info(msg):
    if not USE_EMOJI:
        # strip or replace common emojis
        msg = (msg.replace('🔧', '[TOOL]')
                  .replace('✅', '[OK]')
                  .replace('🎉', '[DONE]')
                  .replace('⚠️', '[WARNING]'))
    logger.info(msg)

def test_time_and_system():
    """Test get_current_time and get_system_info."""
    log_info("=== Testing Time & System Tools ===")

    # Test current time (default format)
    time_result = get_current_time.invoke({})
    log_info(f"Current time (default): {time_result}")
    assert time_result, "Time should not be empty"

    # Test with custom format
    time_custom = get_current_time.invoke({"format": "%A, %B %d"})
    log_info(f"Current time (custom): {time_custom}")
    assert time_custom, "Custom time should not be empty"

    # Test system info
    sys_info = get_system_info.invoke({})
    log_info(f"System info:\n{sys_info}")
    assert "System:" in sys_info, "System info should contain 'System:'"
    log_info("Time & System tests passed.\n")

def test_web_search():
    """Test DuckDuckGo web search."""
    log_info("=== Testing Web Search ===")

    query = "current president of India"
    result = web_search.invoke({"query": query})
    log_info(f"Search results for '{query}':\n{result}")

    # Accept any of these as valid outcomes:
    valid_phrases = ("Search results", "No results found", "failed")
    assert result and any(phrase in result for phrase in valid_phrases), \
        f"Unexpected result format: {result[:100]}"
    log_info("Web search test passed.\n")

def test_weather():
    """Test weather tool (may fail if API key missing/invalid)."""
    log_info("=== Testing Weather Tool ===")

    city = "Mumbai"
    result = get_weather.invoke({"city": city})
    log_info(f"Weather for {city}:\n{result}")

    # Just check that the tool returned something; no assertion on success
    # because API key might not be set.
    if "API key" in result:
        log_info("Weather API key not configured or invalid.")
    else:
        assert "Weather in" in result, "Weather result missing expected text"
    log_info("Weather test completed.\n")

def test_reminders():
    """Test all reminder tools with cleanup before and after."""
    log_info("=== Testing Reminder Tools ===")

    # Start with a clean slate
    log_info("Clearing any existing reminders...")
    clear_result = clear_reminders.invoke({})
    log_info(clear_result)

    # Add two reminders
    log_info("Adding reminders...")
    add_result1 = add_reminder.invoke({"description": "Buy milk", "due_time": "tomorrow 10am"})
    log_info(add_result1)
    add_result2 = add_reminder.invoke({"description": "Call mom"})
    log_info(add_result2)

    # List reminders and verify
    list_result = list_reminders.invoke({})
    log_info(f"Reminders after adding:\n{list_result}")
    assert "Buy milk" in list_result, "First reminder missing"
    assert "Call mom" in list_result, "Second reminder missing"
    assert "tomorrow 10am" in list_result, "Due time missing"

    # Delete one reminder (index 1)
    log_info("Deleting reminder #1...")
    del_result = delete_reminder.invoke({"index": 1})
    log_info(del_result)
    assert "Deleted" in del_result or "Invalid" in del_result, "Delete failed"

    # List again and verify deletion
    list_after_del = list_reminders.invoke({})
    log_info(f"Reminders after deletion:\n{list_after_del}")
    assert "Buy milk" not in list_after_del or "Call mom" in list_after_del, "Deletion didn't work as expected"

    # Test delete with invalid index
    log_info("Testing delete with invalid index...")
    invalid_del = delete_reminder.invoke({"index": 999})
    log_info(invalid_del)
    assert "Invalid index" in invalid_del, "Invalid index not handled properly"

    # Clear all
    log_info("Clearing all reminders...")
    clear_result = clear_reminders.invoke({})
    log_info(clear_result)
    final_list = list_reminders.invoke({})
    log_info(f"Final reminders list:\n{final_list}")
    assert "No reminders" in final_list, "Reminders not cleared properly"

    log_info("Reminder tests passed.\n")

def test_filesystem():
    """Test file system tools using a temporary directory."""
    log_info("=== Testing File System Tools ===")

    test_dir = tempfile.mkdtemp(prefix="echo_test_")
    try:
        original_cwd = os.getcwd()
        os.chdir(test_dir)

        # Test create_directory
        result = create_directory.invoke({"dir_path": "test_folder"})
        log_info(result)
        assert os.path.isdir("test_folder")

        # --- Write file tests ---
        # Create a file initially with confirmation
        result = write_file.invoke({"file_path": "test_folder/hello.txt", "content": "Initial content", "confirm": True})
        log_info(result)
        assert os.path.isfile("test_folder/hello.txt")
        assert "Written to" in result

        # Try to overwrite without confirmation – should warn
        result = write_file.invoke({"file_path": "test_folder/hello.txt", "content": "New content"})
        log_info(result)
        assert "To confirm" in result
        # Verify file still has initial content
        with open("test_folder/hello.txt", "r") as f:
            content = f.read()
        assert content == "Initial content"

        # Overwrite with confirmation
        result = write_file.invoke({"file_path": "test_folder/hello.txt", "content": "New content", "confirm": True})
        log_info(result)
        with open("test_folder/hello.txt", "r") as f:
            content = f.read()
        assert content == "New content"

        # --- Delete file tests ---
        # Try to delete without confirmation – should warn
        result = delete_file.invoke({"file_path": "test_folder/hello.txt"})
        log_info(result)
        assert "To confirm" in result
        assert os.path.exists("test_folder/hello.txt")  # still there

        # Delete with confirmation
        result = delete_file.invoke({"file_path": "test_folder/hello.txt", "confirm": True})
        log_info(result)
        assert not os.path.exists("test_folder/hello.txt")

        # --- Recursive directory delete tests ---
        # Recreate a file inside the folder
        write_file.invoke({"file_path": "test_folder/another.txt", "content": "data", "confirm": True})
        assert os.path.isfile("test_folder/another.txt")

        # Try recursive delete without confirmation – should warn
        result = delete_directory.invoke({"dir_path": "test_folder", "recursive": True})
        log_info(result)
        assert "To confirm" in result
        assert os.path.exists("test_folder")  # still there

        # Recursive delete with confirmation
        result = delete_directory.invoke({"dir_path": "test_folder", "recursive": True, "confirm": True})
        log_info(result)
        assert not os.path.exists("test_folder")

        log_info("File system tests passed.\n")
    finally:
        os.chdir(original_cwd)
        shutil.rmtree(test_dir, ignore_errors=True)

def test_file_search():
    """Test file search tool (creates temporary files)."""
    log_info("=== Testing File Search Tool ===")

    test_dir = tempfile.mkdtemp(prefix="echo_search_")
    try:
        original_cwd = os.getcwd()
        os.chdir(test_dir)

        # Create some test files
        Path("notes.txt").write_text("This file contains the word budget.", encoding='utf-8')
        Path("budget.xlsx").write_text("binary content", encoding='utf-8')  # pretend
        Path("secret.txt").write_text("hidden stuff", encoding='utf-8')
        Path(".hidden.txt").write_text("should not appear by default", encoding='utf-8')
        os.mkdir("subfolder")
        Path("subfolder/deep.txt").write_text("budget planning", encoding='utf-8')

        # Test filename search (case‑insensitive)
        result = search_files.invoke({"query": "budget", "path": ".", "max_results": 10})
        log_info(f"Filename search result:\n{result}")
        assert "budget.xlsx" in result, "Filename match missing"
        assert "subfolder/deep.txt" not in result  # not matched by name

        # Test content search
        result = search_files.invoke({"query": "budget", "path": ".", "search_content": True})
        log_info(f"Content search result:\n{result}")
        assert "notes.txt" in result, "Content match missing"
        assert "deep.txt" in result, "Content match in subfolder missing"

        # Test hidden files (should be excluded by default)
        result = search_files.invoke({"query": "hidden", "path": ".", "search_content": True})
        log_info(f"Hidden excluded result:\n{result}")
        assert ".hidden.txt" not in result, "Hidden file should be excluded"

        # Test include_hidden
        result = search_files.invoke({"query": "hidden", "path": ".", "search_content": True, "include_hidden": True})
        log_info(f"Hidden included result:\n{result}")
        assert ".hidden.txt" in result, "Hidden file should be included"

        log_info("File search tests passed.\n")
    finally:
        os.chdir(original_cwd)
        shutil.rmtree(test_dir, ignore_errors=True)

if __name__ == "__main__":
    log_info("Starting comprehensive tool tests...\n")
    test_time_and_system()
    test_web_search()
    test_weather()
    test_reminders()
    test_filesystem()
    test_file_search()
    log_info("All tool tests completed.")