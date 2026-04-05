"""
PDF Search — A desktop GUI tool to search PDF files by keyword,
open results, and send them in bulk via email.
"""

import os
import smtplib
import subprocess
import sys
import threading
import tkinter as tk
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from tkinter import filedialog, messagebox, scrolledtext, ttk

import PyPDF2


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------

def extract_text_from_pdf(pdf_path: str) -> str:
    """Return all text extracted from *pdf_path*, or an empty string on error."""
    text_parts: list[str] = []
    with open(pdf_path, "rb") as fh:
        reader = PyPDF2.PdfReader(fh)
        for page in reader.pages:
            text_parts.append(page.extract_text() or "")
    return "".join(text_parts)


def open_pdf(pdf_path: str) -> None:
    """Open *pdf_path* with the system default PDF viewer."""
    if sys.platform.startswith("win"):
        os.startfile(pdf_path)  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", pdf_path])
    else:
        subprocess.Popen(["xdg-open", pdf_path])


# ---------------------------------------------------------------------------
# Email dialog
# ---------------------------------------------------------------------------

class EmailDialog(tk.Toplevel):
    """Modal dialog that collects SMTP credentials and recipient details."""

    def __init__(self, parent: tk.Tk, attachments: list[str]) -> None:
        super().__init__(parent)
        self.title("Send PDFs via Email")
        self.resizable(False, False)
        self.grab_set()

        self.attachments = attachments
        self.result: dict | None = None

        self._build_ui()
        self.wait_window()

    def _build_ui(self) -> None:
        pad = {"padx": 8, "pady": 4}
        frame = ttk.Frame(self, padding=12)
        frame.grid(row=0, column=0, sticky="nsew")

        labels = [
            ("SMTP Server:", "smtp_server", "smtp.gmail.com"),
            ("SMTP Port:", "smtp_port", "587"),
            ("Your Email:", "sender_email", ""),
            ("Your Password:", "sender_password", ""),
            ("Recipient(s):", "recipients", ""),
            ("Subject:", "subject", "PDF Files"),
            ("Message:", "message_body", ""),
        ]

        self.entries: dict[str, tk.StringVar] = {}
        for row_idx, (label_text, key, default) in enumerate(labels):
            ttk.Label(frame, text=label_text).grid(row=row_idx, column=0, sticky="w", **pad)
            var = tk.StringVar(value=default)
            self.entries[key] = var
            show = "*" if key == "sender_password" else ""
            if key == "message_body":
                txt = tk.Text(frame, width=40, height=4)
                txt.grid(row=row_idx, column=1, sticky="ew", **pad)
                self._message_widget = txt
            else:
                ttk.Entry(frame, textvariable=var, width=40, show=show).grid(
                    row=row_idx, column=1, sticky="ew", **pad
                )

        info_row = len(labels)
        ttk.Label(
            frame,
            text=f"Attachments: {len(self.attachments)} file(s)",
            foreground="grey",
        ).grid(row=info_row, column=0, columnspan=2, sticky="w", **pad)

        note_row = info_row + 1
        ttk.Label(
            frame,
            text="Tip: For Gmail use an App Password (not your account password).",
            foreground="grey",
            wraplength=380,
        ).grid(row=note_row, column=0, columnspan=2, sticky="w", **pad)

        btn_row = note_row + 1
        ttk.Button(frame, text="Send", command=self._on_send).grid(
            row=btn_row, column=1, sticky="e", **pad
        )
        ttk.Button(frame, text="Cancel", command=self.destroy).grid(
            row=btn_row, column=0, sticky="w", **pad
        )

    def _on_send(self) -> None:
        smtp_server = self.entries["smtp_server"].get().strip()
        smtp_port_str = self.entries["smtp_port"].get().strip()
        sender_email = self.entries["sender_email"].get().strip()
        sender_password = self.entries["sender_password"].get()
        recipients_raw = self.entries["recipients"].get().strip()
        subject = self.entries["subject"].get().strip()
        message_body = self._message_widget.get("1.0", "end-1c")

        if not all([smtp_server, smtp_port_str, sender_email, sender_password, recipients_raw]):
            messagebox.showerror("Missing fields", "Please fill in all required fields.", parent=self)
            return

        try:
            smtp_port = int(smtp_port_str)
        except ValueError:
            messagebox.showerror("Invalid port", "SMTP Port must be a number.", parent=self)
            return

        recipients = [r.strip() for r in recipients_raw.replace(";", ",").split(",") if r.strip()]
        if not recipients:
            messagebox.showerror("No recipients", "Please enter at least one recipient email.", parent=self)
            return

        self.result = {
            "smtp_server": smtp_server,
            "smtp_port": smtp_port,
            "sender_email": sender_email,
            "sender_password": sender_password,
            "recipients": recipients,
            "subject": subject,
            "message_body": message_body,
        }
        self.destroy()


# ---------------------------------------------------------------------------
# Main application window
# ---------------------------------------------------------------------------

class PDFSearchApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("PDF Search")
        self.geometry("900x620")
        self.minsize(700, 480)
        self.configure(bg="#f5f5f5")

        self._folder: str = ""
        self._results: list[str] = []          # absolute paths of matched PDFs
        self._check_vars: list[tk.BooleanVar] = []

        self._build_ui()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Accent.TButton", foreground="white", background="#1565C0", padding=6)
        style.map("Accent.TButton", background=[("active", "#0D47A1")])

        # ---- Top control bar ----
        top = ttk.Frame(self, padding=(10, 8))
        top.pack(fill="x")

        ttk.Label(top, text="Folder:").grid(row=0, column=0, sticky="w", padx=(0, 4))
        self._folder_var = tk.StringVar()
        ttk.Entry(top, textvariable=self._folder_var, width=55, state="readonly").grid(
            row=0, column=1, sticky="ew", padx=(0, 4)
        )
        ttk.Button(top, text="Browse…", command=self._browse_folder).grid(row=0, column=2, padx=(0, 8))

        ttk.Label(top, text="Keyword:").grid(row=0, column=3, sticky="w", padx=(0, 4))
        self._keyword_var = tk.StringVar()
        kw_entry = ttk.Entry(top, textvariable=self._keyword_var, width=28)
        kw_entry.grid(row=0, column=4, sticky="ew", padx=(0, 4))
        kw_entry.bind("<Return>", lambda _e: self._start_search())

        self._search_btn = ttk.Button(
            top, text="🔍 Search", style="Accent.TButton", command=self._start_search
        )
        self._search_btn.grid(row=0, column=5, padx=(0, 4))

        top.columnconfigure(1, weight=1)
        top.columnconfigure(4, weight=1)

        # ---- Results area (scrollable list of checkboxes) ----
        results_frame = ttk.LabelFrame(self, text="Results", padding=6)
        results_frame.pack(fill="both", expand=True, padx=10, pady=(0, 4))

        # canvas + scrollbar for the checkbox list
        self._canvas = tk.Canvas(results_frame, bg="#ffffff", highlightthickness=0)
        vsb = ttk.Scrollbar(results_frame, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)

        self._inner_frame = ttk.Frame(self._canvas)
        self._canvas_window = self._canvas.create_window((0, 0), window=self._inner_frame, anchor="nw")
        self._inner_frame.bind("<Configure>", self._on_inner_configure)
        self._canvas.bind("<Configure>", self._on_canvas_configure)
        self._canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        # Select all / none row
        sel_frame = ttk.Frame(self)
        sel_frame.pack(fill="x", padx=10)
        ttk.Button(sel_frame, text="Select All", command=self._select_all).pack(side="left", padx=2)
        ttk.Button(sel_frame, text="Select None", command=self._select_none).pack(side="left", padx=2)
        self._count_label = ttk.Label(sel_frame, text="")
        self._count_label.pack(side="left", padx=8)

        # ---- Bottom action bar ----
        bottom = ttk.Frame(self, padding=(10, 6))
        bottom.pack(fill="x")

        ttk.Button(bottom, text="📂 Open Selected", command=self._open_selected).pack(side="left", padx=4)
        ttk.Button(
            bottom, text="📧 Send Selected via Email", style="Accent.TButton", command=self._send_selected
        ).pack(side="left", padx=4)

        # ---- Log / status area ----
        log_frame = ttk.LabelFrame(self, text="Log", padding=4)
        log_frame.pack(fill="x", padx=10, pady=(0, 8))
        self._log = scrolledtext.ScrolledText(log_frame, height=5, state="disabled", wrap="word")
        self._log.pack(fill="x")

    # ------------------------------------------------------------------
    # Event helpers
    # ------------------------------------------------------------------

    def _on_inner_configure(self, _event: tk.Event) -> None:
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _on_canvas_configure(self, event: tk.Event) -> None:
        self._canvas.itemconfig(self._canvas_window, width=event.width)

    def _on_mousewheel(self, event: tk.Event) -> None:
        if sys.platform == "darwin":
            self._canvas.yview_scroll(-1 * event.delta, "units")
        else:
            self._canvas.yview_scroll(-1 * (event.delta // 120), "units")

    # ------------------------------------------------------------------
    # Folder browsing
    # ------------------------------------------------------------------

    def _browse_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select folder containing PDFs")
        if folder:
            self._folder = folder
            self._folder_var.set(folder)

    # ------------------------------------------------------------------
    # Search logic
    # ------------------------------------------------------------------

    def _start_search(self) -> None:
        folder = self._folder_var.get().strip()
        keyword = self._keyword_var.get().strip()

        if not folder:
            messagebox.showwarning("No folder", "Please select a folder first.")
            return
        if not keyword:
            messagebox.showwarning("No keyword", "Please enter a keyword to search.")
            return
        if not os.path.isdir(folder):
            messagebox.showerror("Invalid folder", f"Folder does not exist:\n{folder}")
            return

        self._search_btn.configure(state="disabled", text="Searching…")
        self._log_clear()
        self._log_write(f'Searching for "{keyword}" in: {folder}\n')
        threading.Thread(target=self._search_worker, args=(folder, keyword), daemon=True).start()

    def _search_worker(self, folder: str, keyword: str) -> None:
        pdf_files = [f for f in os.listdir(folder) if f.lower().endswith(".pdf")]
        matches: list[str] = []

        if not pdf_files:
            self.after(0, lambda: self._log_write("No PDF files found in the selected folder.\n"))
            self.after(0, self._search_done, matches)
            return

        self.after(0, lambda: self._log_write(f"Found {len(pdf_files)} PDF file(s). Scanning…\n"))

        for filename in pdf_files:
            pdf_path = os.path.join(folder, filename)
            try:
                text = extract_text_from_pdf(pdf_path)
                if keyword.lower() in text.lower():
                    matches.append(pdf_path)
                    self.after(0, lambda fn=filename: self._log_write(f"✅ Found in: {fn}\n"))
                else:
                    self.after(0, lambda fn=filename: self._log_write(f"   Not found: {fn}\n"))
            except Exception as exc:  # noqa: BLE001
                self.after(0, lambda fn=filename, e=exc: self._log_write(f"⚠️  Could not read {fn}: {e}\n"))

        self.after(0, self._search_done, matches)

    def _search_done(self, matches: list[str]) -> None:
        self._results = matches
        self._populate_results(matches)
        count = len(matches)
        self._log_write(f"\nSearch complete — {count} match(es) found.\n")
        self._search_btn.configure(state="normal", text="🔍 Search")

    # ------------------------------------------------------------------
    # Results list (checkboxes)
    # ------------------------------------------------------------------

    def _populate_results(self, paths: list[str]) -> None:
        for widget in self._inner_frame.winfo_children():
            widget.destroy()
        self._check_vars.clear()

        if not paths:
            ttk.Label(self._inner_frame, text="No matches found.", foreground="grey").pack(
                anchor="w", padx=8, pady=4
            )
            self._count_label.configure(text="0 file(s) found")
            return

        for path in paths:
            var = tk.BooleanVar(value=True)
            self._check_vars.append(var)
            chk = ttk.Checkbutton(
                self._inner_frame,
                text=os.path.basename(path),
                variable=var,
                command=self._update_count_label,
            )
            chk.pack(anchor="w", padx=6, pady=2)

        self._update_count_label()

    def _update_count_label(self) -> None:
        selected = sum(v.get() for v in self._check_vars)
        total = len(self._check_vars)
        self._count_label.configure(text=f"{selected}/{total} selected")

    def _select_all(self) -> None:
        for v in self._check_vars:
            v.set(True)
        self._update_count_label()

    def _select_none(self) -> None:
        for v in self._check_vars:
            v.set(False)
        self._update_count_label()

    def _selected_paths(self) -> list[str]:
        return [path for path, var in zip(self._results, self._check_vars) if var.get()]

    # ------------------------------------------------------------------
    # Open selected PDFs
    # ------------------------------------------------------------------

    def _open_selected(self) -> None:
        paths = self._selected_paths()
        if not paths:
            messagebox.showinfo("Nothing selected", "Please select at least one PDF to open.")
            return
        for path in paths:
            try:
                open_pdf(path)
                self._log_write(f"Opened: {os.path.basename(path)}\n")
            except Exception as exc:  # noqa: BLE001
                self._log_write(f"⚠️  Could not open {os.path.basename(path)}: {exc}\n")

    # ------------------------------------------------------------------
    # Email sending
    # ------------------------------------------------------------------

    def _send_selected(self) -> None:
        paths = self._selected_paths()
        if not paths:
            messagebox.showinfo("Nothing selected", "Please select at least one PDF to send.")
            return

        dialog = EmailDialog(self, paths)
        if dialog.result is None:
            return

        params = dialog.result
        self._log_write(
            f"Sending {len(paths)} file(s) to {', '.join(params['recipients'])}…\n"
        )
        threading.Thread(
            target=self._send_worker, args=(paths, params), daemon=True
        ).start()

    def _send_worker(self, paths: list[str], params: dict) -> None:
        try:
            msg = MIMEMultipart()
            msg["From"] = params["sender_email"]
            msg["To"] = ", ".join(params["recipients"])
            msg["Subject"] = params["subject"]
            msg.attach(MIMEText(params["message_body"], "plain"))

            for pdf_path in paths:
                with open(pdf_path, "rb") as fh:
                    part = MIMEBase("application", "octet-stream")
                    part.set_payload(fh.read())
                encoders.encode_base64(part)
                filename = os.path.basename(pdf_path)
                part.add_header("Content-Disposition", f'attachment; filename="{filename}"')
                msg.attach(part)

            with smtplib.SMTP(params["smtp_server"], params["smtp_port"]) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(params["sender_email"], params["sender_password"])
                server.sendmail(
                    params["sender_email"],
                    params["recipients"],
                    msg.as_string(),
                )

            self.after(
                0,
                lambda: self._log_write(
                    f"✅ Email sent successfully to {', '.join(params['recipients'])}!\n"
                ),
            )
            self.after(
                0,
                lambda: messagebox.showinfo(
                    "Email sent",
                    f"Successfully sent {len(paths)} file(s) to:\n{', '.join(params['recipients'])}",
                ),
            )
        except Exception as exc:  # noqa: BLE001
            self.after(
                0,
                lambda e=exc: (
                    self._log_write(f"⚠️  Failed to send email: {e}\n"),
                    messagebox.showerror("Send failed", f"Could not send email:\n{e}"),
                ),
            )

    # ------------------------------------------------------------------
    # Log helpers
    # ------------------------------------------------------------------

    def _log_write(self, text: str) -> None:
        self._log.configure(state="normal")
        self._log.insert("end", text)
        self._log.see("end")
        self._log.configure(state="disabled")

    def _log_clear(self) -> None:
        self._log.configure(state="normal")
        self._log.delete("1.0", "end")
        self._log.configure(state="disabled")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app = PDFSearchApp()
    app.mainloop()
