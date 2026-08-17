import json
import os

# 1. Resolve the path to the 'data/' directory dynamically
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")

def read_json_file(filename: str) -> list:
    """Helper to read a JSON file from the data directory."""
    # 2. Build the full absolute path of the file
    filepath = os.path.join(DATA_DIR, filename)
    
    # 3. Prevent crashing if the file is missing
    if not os.path.exists(filepath):
        return []
        
    try:
        # 4. Open and load the text content as a Python list/dict
        with open(filepath, "r") as f:
            return json.load(f)
    except Exception as e:
        print(f"Error reading {filename}: {e}")
        return []
