import re

def parse_transcript(text):
    entry_pattern = re.compile(
        r'(?P<time>\d{2} \d{2} \d{2} \d{2})\s+(?P<speaker>[A-Z]{2,3})\s+(?P<line>.+)'
    )
    merged_entry_pattern = re.compile(
        r'(?P<time>\d{2} \d{2} \d{2} \d{2})(?P<speaker>[A-Z]{2,3})(?P<line>.+)'
    )
    # This will find any embedded timestamp + speaker + message inside a line
    embedded_entry_splitter = re.compile(
        r'(?P<prefix>.*?)\b(?P<time>\d{2} \d{2} \d{2} \d{2})\s+(?P<speaker>[A-Z]{2,3})(?P<line>.+)'
    )
    continuation_pattern = re.compile(r'^\s{10,}(.+)$')
    cleanup_pattern = re.compile(
        r'(APOLLO 11 - Onboard Voice Transcription|DAY \d+|Page \d+|\bJ u l y\b.*|\s{2,}\d{1,3}\s*$)',
        re.IGNORECASE
    )
    standalone_number = re.compile(r'^\d{1,3}$')

    transcript = []
    current_entry = None

    for raw_line in text.splitlines():
        line = raw_line.strip()

        if not line or standalone_number.fullmatch(line):
            continue

        match = entry_pattern.match(raw_line)
        merged_match = merged_entry_pattern.match(line)

        if match:
            if current_entry:
                transcript.append(current_entry)
            current_entry = {
                'time': match.group("time"),
                'speaker': match.group("speaker"),
                'text': match.group("line").strip()
            }
            continue
        elif merged_match:
            if current_entry:
                transcript.append(current_entry)
            current_entry = {
                'time': merged_match.group("time"),
                'speaker': merged_match.group("speaker"),
                'text': merged_match.group("line").strip()
            }
            continue

        # Handle embedded timestamp line inside another line
        embedded = embedded_entry_splitter.search(line)
        if embedded:
            # Finish previous entry if applicable
            if current_entry and embedded.group("prefix").strip():
                current_entry["text"] += " " + embedded.group("prefix").strip()
                transcript.append(current_entry)

            # Start new entry from embedded section
            current_entry = {
                'time': embedded.group("time"),
                'speaker': embedded.group("speaker"),
                'text': embedded.group("line").strip()
            }
            continue

        # Continuation line
        continuation = continuation_pattern.match(raw_line)
        if continuation and current_entry:
            current_entry["text"] += " " + continuation.group(1).strip()
        elif current_entry:
            current_entry["text"] += " " + line

    if current_entry:
        transcript.append(current_entry)

    # Final cleanup
    cleaned_transcript = []
    for entry in transcript:
        cleaned_text = cleanup_pattern.sub("", entry["text"]).strip()
        if cleaned_text:
            cleaned_transcript.append({
                "time": entry["time"],
                "speaker": entry["speaker"],
                "text": cleaned_text
            })

    return cleaned_transcript




# Example usage
if __name__ == "__main__":

    input_file = "a11transscript_cm.txt"
    output_file = "a11transscript_cleaned.json"

    with open(input_file, "r", encoding="utf-8") as f:
        raw_text = f.read()

    dialogue_by_speaker = parse_transcript(raw_text)

    # Optional: print or export as JSON
    import json
    with open(output_file, "w", encoding="utf-8") as out_file:
        json.dump(dialogue_by_speaker, out_file, indent=2)

    print("Parsing complete. Output saved to parsed_output.json.")
