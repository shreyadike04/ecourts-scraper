import pdfkit
import os
import requests

def generate_pdf(cause_item, output_folder):
    """
    Downloads PDF from cause_item['pdf_url'] and saves in structured folder
    """
    judge = cause_item['judge'].replace(' ', '_')
    court = cause_item['court'].replace(' ', '_')
    pdf_url = cause_item['pdf_url']

    folder_path = os.path.join(output_folder, court)
    os.makedirs(folder_path, exist_ok=True)

    pdf_path = os.path.join(folder_path, f"{judge}.pdf")

    # Download PDF
    response = requests.get(pdf_url)
    if response.status_code == 200:
        with open(pdf_path, 'wb') as f:
            f.write(response.content)
    else:
        raise Exception(f"Failed to download PDF for {judge}")

    return pdf_path
