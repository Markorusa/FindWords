import re
import json

def parse_transcript(text):
    entry_pattern = re.compile(
        r'^(?P<time>\d{2} \d{2} \d{2} \d{2})\s+(?P<speaker>PRESIDENT NIXON|[A-Z]{2,5})\s+(?P<line>.+)$'
    )
    continuation_pattern = re.compile(r'^\s{20,}(.+)')  # Indented continuation lines

    cleanup_pattern = re.compile(
        r'(APOLLO 11 - AIR-TO-GROUND VOICE TRANSCRIPTION|DAY \d+|Page \d+|'
        r'NATIONAL AERONAUTICS AND SPACE ADMINISTRATION|MANNED SPACECRAFT CENTER|'
        r'\(GOSS NET 1\)|TAPE \d+/\d+|»» END OF TAPE ««|^\s*\d+\s*$|^\s*$|'
        r'^t\s*a\s*p\s*e\s*\d+\s*[–-]\s*t\s*a\s*p\s*e\s*\d+\s*$)',
        re.IGNORECASE
    )
    asterisk_explainer_removal = re.compile(
        r'\*{3} +Three +asterisks +denote +clipping +of +word[s]? *(and|or|&nd)? +phrases[^\w]*',
        re.IGNORECASE
    )

    transcript = []
    current_entry = None

    for raw_line in text.splitlines():
        if cleanup_pattern.search(raw_line):
            continue

        match = entry_pattern.match(raw_line)
        continuation = continuation_pattern.match(raw_line)

        if match:
            if current_entry:
                transcript.append(current_entry)
            text_line = asterisk_explainer_removal.sub('', match.group("line")).strip()
            current_entry = {
                "time": match.group("time"),
                "speaker": match.group("speaker"),
                "text": text_line
            }

        elif continuation and current_entry:
            line = asterisk_explainer_removal.sub('', continuation.group(1)).strip()
            if line:
                current_entry["text"] += " " + line

        elif current_entry and raw_line.strip():
            line = asterisk_explainer_removal.sub('', raw_line.strip())
            if line:
                current_entry["text"] += " " + line

    if current_entry:
        transcript.append(current_entry)

    return transcript

# Example usage
if __name__ == "__main__":
    input_file = "a11transcript_tec.txt"
    output_file = "a11transcript_tec_cleaned.json"

    with open(input_file, "r", encoding="utf-8") as f:
        raw_text = f.read()

    cleaned_transcript = parse_transcript(raw_text)

    with open(output_file, "w", encoding="utf-8") as out_file:
        json.dump(cleaned_transcript, out_file, indent=2)

    print("Parsing complete. Output saved to", output_file)
