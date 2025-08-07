import pdfplumber
from utils import extract_field, parse_indonesian_number
import yaml
import os
import re

# Load regex patterns from YAML
with open("config.yaml", "r") as file:
    CONFIG = yaml.safe_load(file)

# Global variables for stock mappings
STOCK_CODE_TO_NAME = {}
STOCK_NAME_TO_CODE = {}


def load_stock_mappings():
    """Load stock code to company name mappings from srclist.txt"""
    global STOCK_CODE_TO_NAME, STOCK_NAME_TO_CODE

    if STOCK_CODE_TO_NAME:  # Already loaded
        return

    try:
        with open("srclist.txt", "r", encoding="utf-8") as f:
            lines = f.readlines()

        for line in lines[1:]:  # Skip header
            line = line.strip()
            if not line:
                continue

            parts = line.split("\t")
            if len(parts) >= 2:
                code = parts[0].strip()
                name = parts[1].strip()

                if code and name:
                    STOCK_CODE_TO_NAME[code] = name
                    STOCK_NAME_TO_CODE[name] = code

                    # Also create partial name mappings for better matching
                    # Remove common suffixes for more flexible matching
                    clean_name = re.sub(r"\s+Tbk\.?.*$", "", name, flags=re.IGNORECASE)
                    clean_name = re.sub(
                        r"\s+\(Persero\).*$", "", clean_name, flags=re.IGNORECASE
                    )
                    if clean_name != name and clean_name not in STOCK_NAME_TO_CODE:
                        STOCK_NAME_TO_CODE[clean_name] = code

        print(f"[INFO] Loaded {len(STOCK_CODE_TO_NAME)} stock mappings")

    except FileNotFoundError:
        print("[WARNING] srclist.txt not found. Stock name extraction will be limited.")
    except Exception as e:
        print(f"[ERROR] Failed to load stock mappings: {e}")


def extract_text_from_pdf(pdf_path):
    try:
        with pdfplumber.open(pdf_path) as pdf:
            return "\n".join(page.extract_text() or "" for page in pdf.pages)
    except Exception as e:
        print(f"[ERROR] Failed to read {pdf_path}: {e}")
        return ""


def extract_stocks_by_code(text):
    """Extract stocks using SAHAM [CODE] (percentage%) format"""
    predefined_stocks = {
        "BBRI",
        "BBCA",
        "BMRI",
        "TLKM",
        "ASII",
        "BBNI",
        "GOTO",
        "AMMN",
        "ICBP",
        "AKRA",
        "ADHI",
        "ANTM",
        "BSDE",
        "CPIN",
        "INTP",
        "JSMR",
        "KLBF",
        "MNCN",
        "PGAS",
        "SMGR",
        "TOWR",
        "UNTR",
        "WSKT",
    }

    # Find all stock patterns
    stock_pattern = r"SAHAM ([A-Z]{3,5}) \(([0-9.,]+)%\)"
    matches = re.findall(stock_pattern, text)

    stock_data = {}
    for stock_code, percentage in matches:
        stock_data[f"stock_{stock_code.lower()}"] = parse_indonesian_number(percentage)
        # Also try to find stocks not in predefined list
        if stock_code not in predefined_stocks:
            print(f"[INFO] Found new stock code: {stock_code}")

    return stock_data


def extract_stocks_by_name(text):
    """Extract stocks using Company Name percentage% format"""
    load_stock_mappings()

    stock_data = {}

    # Pattern to match company names followed by percentage
    # Looking for lines like "Bank Central Asia 8.87%" or "Telkom Indonesia 7.54%"
    name_patterns = [
        r"([A-Z][^0-9\n]+?)\s+([0-9.,]+)%",  # Company Name 8.87%
        r"([A-Za-z\s&\.\(\)]+)\s+([0-9.,]+)%",  # More flexible pattern
    ]

    for pattern in name_patterns:
        matches = re.findall(pattern, text)

        for company_name, percentage in matches:
            company_name = company_name.strip()

            # Skip very short names or obvious non-companies
            if len(company_name) < 4 or company_name.lower() in [
                "kas",
                "saham",
                "deposito",
            ]:
                continue

            # Try to find matching stock code
            stock_code = None

            # Direct match
            if company_name in STOCK_NAME_TO_CODE:
                stock_code = STOCK_NAME_TO_CODE[company_name]
            else:
                # Try partial matching
                for registered_name, code in STOCK_NAME_TO_CODE.items():
                    if (
                        company_name.lower() in registered_name.lower()
                        or registered_name.lower() in company_name.lower()
                    ):
                        # Additional validation - avoid very short matches
                        if len(registered_name) > 6 and len(company_name) > 6:
                            stock_code = code
                            break

            if stock_code:
                field_name = f"stock_{stock_code.lower()}"
                parsed_percentage = parse_indonesian_number(percentage)
                if (
                    parsed_percentage and parsed_percentage > 0.1
                ):  # Filter out very small percentages
                    stock_data[field_name] = parsed_percentage
                    print(
                        f"[INFO] Matched '{company_name}' to {stock_code} ({parsed_percentage}%)"
                    )

    return stock_data


def extract_dynamic_stocks(text):
    """Extract stocks using both code and name patterns"""
    stock_data = {}

    # Extract by stock codes (SAHAM format)
    code_stocks = extract_stocks_by_code(text)
    stock_data.update(code_stocks)

    # Extract by company names
    name_stocks = extract_stocks_by_name(text)

    # Merge name-based stocks, avoiding duplicates
    for key, value in name_stocks.items():
        if key not in stock_data:  # Don't overwrite code-based extractions
            stock_data[key] = value

    return stock_data


def extract_portfolio_percentages(text):
    """Enhanced portfolio percentage extraction for multi-line formats"""
    portfolio_data = {}

    # Handle BNI-style format: "% Portofolio\n11%\n89%\nKas & Deposito Saham"
    portofolio_match = re.search(
        r"% Portofolio\s*\n(\d+)%\s*\n(\d+)%\s*\nKas & Deposito Saham", text
    )
    if portofolio_match:
        kas_percentage = float(portofolio_match.group(1))
        saham_percentage = float(portofolio_match.group(2))
        portfolio_data["portfolio_kas_percentage"] = kas_percentage
        portfolio_data["portfolio_saham_percentage"] = saham_percentage
        return portfolio_data

    # Handle BNP-style format: "Saham 86.46%", "Deposito 9.07%", etc.
    saham_match = re.search(r"Saham\s+([0-9.,]+)%", text)
    if saham_match:
        portfolio_data["portfolio_saham_percentage"] = parse_indonesian_number(
            saham_match.group(1)
        )

    deposito_match = re.search(r"Deposito\s+([0-9.,]+)%", text)
    if deposito_match:
        portfolio_data["portfolio_kas_percentage"] = parse_indonesian_number(
            deposito_match.group(1)
        )

    pendapatan_tetap_match = re.search(r"Pendapatan Tetap\s+([0-9.,]+)%", text)
    if pendapatan_tetap_match:
        portfolio_data["portfolio_pendapatan_tetap_percentage"] = (
            parse_indonesian_number(pendapatan_tetap_match.group(1))
        )

    kas_match = re.search(r"Kas\s+([0-9.,]+)%", text)
    if kas_match and "portfolio_kas_percentage" not in portfolio_data:
        portfolio_data["portfolio_kas_percentage"] = parse_indonesian_number(
            kas_match.group(1)
        )

    return portfolio_data


def extract_values(text):
    data = {}

    # Extract standard fields from config
    for key, field in CONFIG["fields"].items():
        raw_val = extract_field(text, field["regex"])

        # Check if field is text type, otherwise process as number
        if field.get("type") == "text":
            data[key] = raw_val
        else:
            num_val = parse_indonesian_number(raw_val)
            data[key] = num_val

    # Enhanced portfolio extraction
    portfolio_data = extract_portfolio_percentages(text)
    data.update(portfolio_data)

    # Enhanced dynamic stock extraction (both codes and names)
    dynamic_stocks = extract_dynamic_stocks(text)
    data.update(dynamic_stocks)

    # Calculate total if possible
    if data.get("harga_unit") and data.get("jumlah_unit"):
        data["total"] = data["harga_unit"] * data["jumlah_unit"]
    else:
        data["total"] = None

    return data
