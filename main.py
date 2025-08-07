import os
import pandas as pd
from extractor import extract_text_from_pdf, extract_values
from tqdm import tqdm
import datetime

PDF_DIR = "pdfs"
OUTPUT_FILE = "output/stock_holdings.xlsx"


def extract_stock_holdings(raw_results):
    """Extract only individual stock holdings with percentages"""
    stock_holdings = []

    for result in raw_results:
        filename = result.get("filename", "Unknown")
        fund_name = result.get("fund_name", "N/A")

        # Extract all stock holdings
        for key, value in result.items():
            if key.startswith("stock_") and value is not None and value > 0:
                stock_code = key.replace("stock_", "").upper()
                stock_data = {
                    "Fund File": filename,
                    "Fund Name": fund_name,
                    "Stock Code": stock_code,
                    "Percentage (%)": value,
                }
                stock_holdings.append(stock_data)

    return stock_holdings


def save_stock_holdings_excel(stock_holdings, output_file):
    """Save stock holdings to a clean Excel file"""

    try:
        if not stock_holdings:
            print("[WARNING] No stock holdings found to save")
            return False

        # Convert to DataFrame
        df = pd.DataFrame(stock_holdings)

        # Sort by fund file, then by percentage (descending)
        df = df.sort_values(["Fund File", "Percentage (%)"], ascending=[True, False])

        # Write to Excel
        with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name="Stock_Holdings", index=False)

            # Format the sheet
            worksheet = writer.sheets["Stock_Holdings"]

            # Auto-adjust column widths
            for column in worksheet.columns:
                max_length = 0
                column_letter = column[0].column_letter

                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass

                adjusted_width = min(max_length + 2, 50)
                worksheet.column_dimensions[column_letter].width = adjusted_width

        print(f"[INFO] Stock holdings report saved to {output_file}")
        print(
            f"[INFO] Found {len(df)} stock holdings across {df['Fund File'].nunique()} funds"
        )
        print(f"[INFO] Unique stocks: {df['Stock Code'].nunique()}")

        # Show preview of top holdings
        if len(df) > 0:
            print("\n[INFO] Preview of top holdings:")
            print(df.head(10).to_string(index=False))

        return True

    except PermissionError:
        print(f"[WARNING] Cannot write to {output_file} - file may be open in Excel")

        # Try with timestamp suffix
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        base_name = output_file.replace(".xlsx", "")
        fallback_file = f"{base_name}_{timestamp}.xlsx"

        return save_stock_holdings_excel(stock_holdings, fallback_file)

    except Exception as e:
        print(f"[ERROR] Failed to save stock holdings file: {e}")
        return False


def process_all_pdfs():
    results = []
    os.makedirs("output", exist_ok=True)

    print("[INFO] Starting PDF extraction...")
    for filename in tqdm(os.listdir(PDF_DIR)):
        if not filename.lower().endswith(".pdf"):
            continue
        path = os.path.join(PDF_DIR, filename)
        text = extract_text_from_pdf(path)
        data = extract_values(text)
        data["filename"] = filename
        results.append(data)

    print("[INFO] Extracting stock holdings...")

    # Extract only stock holdings
    stock_holdings = extract_stock_holdings(results)

    # Save simplified report
    if stock_holdings:
        save_stock_holdings_excel(stock_holdings, OUTPUT_FILE)
        print("[INFO] Stock holdings extraction complete!")
    else:
        print("[WARNING] No stock holdings found in any PDF files")


if __name__ == "__main__":
    process_all_pdfs()
