"""Fix regex character class patterns - put hyphen at end of character class."""
import os

filepath = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "app", "services", "document_extractor.py"
)

with open(filepath, "r", encoding="utf-8") as f:
    content = f.read()

# Replace [':.-\s] with [':.\\s-] — put hyphen at END of character class
old = "[':.-\\s]"
new = "[':.\\s-]"
count = content.count(old)
print(f"Found {count} occurrences of [':.-\\s]")
content = content.replace(old, new)

with open(filepath, "w", encoding="utf-8") as f:
    f.write(content)

print(f"Fixed {count} occurrences -> [':.\\s-]")
