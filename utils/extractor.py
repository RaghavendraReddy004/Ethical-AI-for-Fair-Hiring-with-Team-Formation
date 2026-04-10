import zipfile
import tempfile
import os
import pdfplumber
from docx import Document
import logging

def extract_resumes_from_zip(zip_path):
    extracted_data = []
    with tempfile.TemporaryDirectory() as tmpdirname:
        try:
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(tmpdirname)
                
            for root, dirs, files in os.walk(tmpdirname):
                for file in files:
                    file_path = os.path.join(root, file)
                    if file.startswith('.') or file.startswith('__MACOSX'):
                        continue # Skip hidden files
                    
                    text = ""
                    if file.endswith('.pdf'):
                        text = extract_text_from_pdf(file_path)
                    elif file.endswith('.docx'):
                        text = extract_text_from_docx(file_path)
                        
                    if text:
                        extracted_data.append({"filename": file, "text": text})
        except zipfile.BadZipFile:
            logging.error("Invalid ZIP file")
    return extracted_data

def extract_text_from_pdf(pdf_path):
    try:
        text = ""
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        return text.strip()
    except Exception as e:
        logging.error(f"Error reading PDF {pdf_path}: {e}")
        return ""

def extract_text_from_docx(docx_path):
    try:
        doc = Document(docx_path)
        text = "\n".join([para.text for para in doc.paragraphs])
        return text.strip()
    except Exception as e:
        logging.error(f"Error reading DOCX {docx_path}: {e}")
        return ""
