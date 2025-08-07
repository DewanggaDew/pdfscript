import re


def extract_field(text, pattern):
    match = re.search(pattern, text)
    if match:
        # Handle multiple capture groups - return first non-empty group
        for group in match.groups():
            if group:
                return group
        # If no groups, return the full match
        return match.group(0)
    return None


def parse_indonesian_number(text):
    # Convert IDR formatted numbers like "2.668" or "9.000.000.000" to float
    if not text:
        return None

    # Strip whitespace and handle non-breaking spaces and other whitespace characters
    text = str(text).strip().replace("\xa0", "").replace("\u00a0", "")

    # Special handling for NAB format like "8 88.48" - this is likely a formatting issue
    # where the actual value is just the decimal part
    if re.match(r"^\d+\s+\d{2}\.\d{2}$", text):  # Pattern like "8 88.48"
        parts = text.split()
        if len(parts) == 2 and "." in parts[1]:
            # Take the decimal part as the main value
            text = parts[1]
    elif re.match(r"^\d+\s+\d{1,3}$", text):  # Pattern like "8 88" (without decimal)
        parts = text.split()
        if len(parts) == 2:
            # If the first number is single digit and second is 2-3 digits,
            # it's likely the second number is the actual value
            if len(parts[0]) <= 2 and len(parts[1]) <= 3:
                text = parts[1]
            else:
                # Otherwise treat as thousands
                text = "".join(parts)

    # Remove any remaining non-digit characters except dots and commas
    text = re.sub(r"[^\d.,]", "", text)

    if not text:
        return None

    try:
        # Context-aware parsing: determine if dots are decimal or thousands separators
        if "," in text and "." in text:
            # Both comma and dot present - Indonesian format: dots=thousands, comma=decimal
            return float(text.replace(".", "").replace(",", "."))
        elif "." in text:
            # Only dots present - need to determine context
            parts = text.split(".")
            if len(parts) == 2 and len(parts[1]) <= 2 and len(parts[0]) <= 3:
                # Pattern like "9.84" or "12.34" - likely decimal
                return float(text)
            elif len(parts) > 2:
                # Multiple dots like "1.000.000" - thousands separators
                return float(text.replace(".", ""))
            elif len(parts) == 2 and len(parts[1]) > 2:
                # Pattern like "1000.000" - likely thousands separator
                return float(text.replace(".", ""))
            else:
                # Single dot, ambiguous - check if it looks like a decimal
                if len(parts[1]) <= 2:
                    return float(text)  # Treat as decimal
                else:
                    return float(text.replace(".", ""))  # Treat as thousands
        elif "," in text:
            # Only comma present - decimal separator
            return float(text.replace(",", "."))
        else:
            # No separators - just a whole number
            return float(text)

    except ValueError as e:
        print(f"[WARNING] Could not parse number '{text}': {e}")
        return None
