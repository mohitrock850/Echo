import logging
import os
from datetime import datetime

# Create a logs directory if it doesn't exist
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

# Generate a log file name based on the current date
log_filename = datetime.now().strftime("%Y-%m-%d_companion.log")
log_filepath = os.path.join(LOG_DIR, log_filename)

# Configure the custom logger
logger = logging.getLogger("VoiceCompanionAgent")
logger.setLevel(logging.DEBUG) # Set to DEBUG to capture everything

# Create handlers: one for the file, one for the console
file_handler = logging.FileHandler(log_filepath)
file_handler.setLevel(logging.DEBUG)

console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO) # Keep console clean (INFO only)

# Create a standard format for the logs
formatter = logging.Formatter(
    "%(asctime)s | %(levelname)s | [%(filename)s:%(lineno)d] | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

file_handler.setFormatter(formatter)
console_handler.setFormatter(formatter)

# Add handlers to the logger
logger.addHandler(file_handler)
logger.addHandler(console_handler)