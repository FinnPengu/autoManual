import os
import re
from pathlib import Path
from typing import List, Tuple

# --- Konfiguration ---
INPUT_FILE = "conv_output_qca_09_25.md"      # Pandoc Output Datei
OUTPUT_DIR = "mdbook_src"                   # Zielverzeichnis für mdBook-Dateien
# Wir splitten auf Level 1 (#), Level 2 (##) und Level 3 (###) Überschriften.

# --- Reguläre Ausdrücke ---
IMAGE_ATTR_RE = re.compile(r'(!\[[^\]]*\]\([^)]*\))\s*\{[^\}]*\}', re.DOTALL)
HEADING_RE = re.compile(r"^(#{1,3})\s+(.*)")

# --- Hilfsfunktionen ---
def slugify(title: str) -> str:
    """Erstellt einen sauberen, URL-freundlichen Slug aus einem Titel."""
    title = re.sub(r'^\d+(\.\d+)*\s*', '', title).strip()
    title = re.sub(r'\[\d+\]\(#.*?\)|\s*\[\d+\]$', '', title).strip()
    return re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-') or 'untitled'

def clean_images(text: str) -> str:
    """Entfernt Pandoc-Attribute von Markdown-Bildern."""
    return IMAGE_ATTR_RE.sub(r'\1', text)

def split_markdown(text: str) -> List[Tuple[str, str, int]]:
    """
    Teilt den Text anhand von Überschriften auf.
    Gibt eine Liste von (Titel, Inhalt, Level) zurück.
    """
    chapters = []
    current_lines = []
    current_title = ""
    current_level = 0
    
    for line in text.splitlines(keepends=True):
        m = HEADING_RE.match(line)
        if m:
            if current_lines and current_title:
                chapters.append((current_title, "".join(current_lines), current_level))
            
            current_level = len(m.group(1))
            current_title = m.group(2).strip()
            current_lines = [line] 
        else:
            current_lines.append(line)
    
    if current_lines and current_title:
        chapters.append((current_title, "".join(current_lines), current_level))
        
    return chapters

def create_summary(processed_chapters: List[Tuple[str, str, int]]) -> str:
    """Erstellt den Inhalt der SUMMARY.md im gewünschten benutzerdefinierten Format."""
    summary_lines = ["# Summary", "", "---"]
    
    summary_lines.append("[**Welcome to QCA!**](welcome.md)  ")
    summary_lines.append("[**Contact Details QCA**](contact.md)  ")
    summary_lines.append("[**Content of this manual**](links.md)  ")
    summary_lines.append("\n---")
    
    last_main_chapter_num = -1

    for fname, title, level in processed_chapters:
        clean_title = re.sub(r'^\d+(\.\d+)*\s*', '', title).strip()
        
        num_match = re.match(r'^(\d+)', title)
        current_main_chapter_num = int(num_match.group(1)) if num_match else -1
        
        if level == 1 and current_main_chapter_num != last_main_chapter_num:
            if last_main_chapter_num != -1:
                summary_lines.append("\n---")
            
            role_title = ""
            if "user" in clean_title.lower(): role_title = "User Roles"
            elif "organization" in clean_title.lower(): role_title = "Organization Role"
            elif "risk manager" in clean_title.lower(): role_title = "Risk Manager Role"
            elif "supplier" in clean_title.lower(): role_title = "Supplier Role"

            if role_title:
                summary_lines.append(f"# {role_title}")
            last_main_chapter_num = current_main_chapter_num

        indent = "    " * (level - 1)
        link_text = f"**{clean_title}**" if level == 1 else clean_title
        summary_lines.append(f"{indent}- [{link_text}]({fname})")
            
    return "\n".join(summary_lines)

def create_links_page(processed_chapters: List[Tuple[str, str, int]]) -> str:
    """Erstellt den Inhalt für die Seite links.md."""
    lines = ["# Content of this manual\n"]
    for fname, title, level in processed_chapters:
        clean_title = re.sub(r'^\d+(\.\d+)*\s*', '', title).strip()
        indent = "    " * (level - 1)
        lines.append(f"{indent}* [{clean_title}]({fname})")
    return "\n".join(lines)

def main():
    """Hauptfunktion zum Lesen, Aufteilen und Schreiben der Dateien."""
    print(f"Lese Quelldatei: {INPUT_FILE}")
    
    try:
        raw = Path(INPUT_FILE).read_text(encoding="utf-8")
    except FileNotFoundError:
        print(f"Fehler: Die Datei '{INPUT_FILE}' wurde nicht gefunden.")
        return

    raw = clean_images(raw)
    Path(OUTPUT_DIR).mkdir(exist_ok=True)

    # --- Trennt den Welcome-Inhalt (alles vor der ersten Überschrift) vom Rest ---
    first_heading_match = HEADING_RE.search(raw)
    content_for_splitting = raw
    written_count = 0
    
    if first_heading_match:
        welcome_content = raw[:first_heading_match.start()]
        if welcome_content.strip():
            Path(OUTPUT_DIR, "welcome.md").write_text(welcome_content.strip(), encoding="utf-8")
            written_count += 1
            print("Datei 'welcome.md' erstellt.")
        # Der Rest der Datei wird normal verarbeitet
        content_for_splitting = raw[first_heading_match.start():]

    # --- Verarbeitet alle Kapitel mit Überschriften ---
    chapters = split_markdown(content_for_splitting)
    if not chapters:
        print("Konnte keine Kapitel mit Überschriften finden.")
        return
    
    numbered_chapters_for_summary = []
    
    print(f"Schreibe {len(chapters)} weitere Kapiteldateien nach '{OUTPUT_DIR}'...")
    for title, content, level in chapters:
        clean_title_lower = title.lower()
        
        # Ignoriert das Pandoc-Inhaltsverzeichnis
        if "table of contents" in clean_title_lower:
            continue

        # Spezialregel für contact.md
        if "contact details" in clean_title_lower:
            Path(OUTPUT_DIR, "contact.md").write_text(content.strip(), encoding="utf-8")
            written_count += 1
            continue
            
        # Verarbeitet alle regulären, nummerierten Kapitel
        slug = slugify(title)
        num_match = re.match(r'^\d+(\.\d+)*', title)
        number_prefix = num_match.group(0) if num_match else ''
        
        fname = f"{number_prefix}-{slug}.md" if number_prefix else f"{slug}.md"
            
        Path(OUTPUT_DIR, fname).write_text(content.strip(), encoding="utf-8")
        written_count += 1
        
        numbered_chapters_for_summary.append((fname, title, level))

    # --- Erstellt die abgeleiteten Dateien ---
    links_content = create_links_page(numbered_chapters_for_summary)
    Path(OUTPUT_DIR, "links.md").write_text(links_content, encoding="utf-8")
    written_count += 1
    
    summary_content = create_summary(numbered_chapters_for_summary)
    summary_path = Path(OUTPUT_DIR, "SUMMARY.md")
    summary_path.write_text(summary_content, encoding="utf-8")
    
    print("-" * 50)
    print(f"Erfolg: {written_count} Inhaltsdateien in '{OUTPUT_DIR}' erstellt (+ SUMMARY.md).")
    print(f"mdBook SUMMARY.md wurde erfolgreich generiert.")
    print("-" * 50)
    print("Nächste Schritte:")
    print(f"1. Navigieren Sie in das Verzeichnis: cd {OUTPUT_DIR}")
    print("2. Führen Sie 'mdbook serve' aus, um Ihr Buch zu starten.")


if __name__ == "__main__":
    main()