# PDF Search

A Python desktop application that lets you search PDF files by keyword, open matching files, and send them in bulk via email.

---

## Features

| Feature | Details |
|---|---|
| 🔍 Keyword search | Scans every page of every PDF in a chosen folder |
| ☑️ Bulk selection | Check / uncheck individual results or use *Select All / None* |
| 📂 Open PDFs | Opens selected PDFs with the system default viewer |
| 📧 Bulk email | Sends all selected PDFs as attachments via any SMTP server |

---

## Requirements

- Python 3.10 or newer
- [PyPDF2](https://pypdf2.readthedocs.io/) — PDF text extraction
- [PyInstaller](https://pyinstaller.org/) — only needed to build the EXE

Install dependencies:

```bash
pip install -r requirements.txt
```

---

## Run from source

```bash
python pdf_search.py
```

---

## Build a standalone EXE (Windows)

```bash
pip install pyinstaller
pyinstaller pdf_search.spec
```

The executable will be created at `dist/PDFSearch.exe`.

> **Note for Gmail users:** Use an [App Password](https://support.google.com/accounts/answer/185833) instead of your regular account password.

---

## Usage

1. Click **Browse…** and select the folder containing your PDF files.
2. Type a keyword in the **Keyword** box and press **Enter** or click **🔍 Search**.
3. Matching files appear in the results list — all are pre-selected.
4. Click **📂 Open Selected** to open individual files.
5. Click **📧 Send Selected via Email** to email all checked files as attachments.
