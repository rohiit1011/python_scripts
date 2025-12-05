import os
from pdf2image import convert_from_path
import pytesseract
from openpyxl import Workbook

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

def convert_marathi_scanned_pdf_to_excel(pdf_path):
    if not os.path.exists(pdf_path):
        print("PDF not found")
        return
    
    base = os.path.splitext(pdf_path)[0]
    excel_path = base + ".xlsx"

    wb = Workbook()
    ws = wb.active
    ws.title = "Extracted Data"
    row_num = 1

    print("Converting PDF pages to images...")
    pages = convert_from_path(
        pdf_path, 
        dpi=300, 
        poppler_path=r"E:\Project\PyTorch\Release-25.11.0-0\poppler-25.11.0\Library\bin"
    )

    for idx, page in enumerate(pages):
        print(f"OCR processing page {idx+1}/{len(pages)}...")
        text = pytesseract.image_to_string(page, lang="mar")

        for line in text.split("\n"):
            line = line.strip()
            if line:
                ws.cell(row=row_num, column=1).value = line
                row_num += 1

    wb.save(excel_path)
    print(f"Excel successfully saved at: {excel_path}")

convert_marathi_scanned_pdf_to_excel(r"Namuna8_567093005.pdf")
