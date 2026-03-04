import json
import csv


def compare_emotions(json_file, csv_file, output_file, txt_report_file, csv_threshold, json_threshold):
    # --- Load JSON file A ---
    with open(json_file, 'r', encoding='utf-8') as f:
        json_data = json.load(f)
        if not isinstance(json_data, list):
            raise ValueError("Input JSON must be a list of objects.")

    # --- Load CSV file B ---
    csv_data = []
    with open(csv_file, 'r', encoding='utf-8', newline='') as f:
        reader = csv.reader(f)
        for idx, row in enumerate(reader):
            if not row:
                continue
            try:
                time = row[0].strip()
                speaker = row[1].strip()
                text = row[2].strip()
                emotions = json.loads(row[3].replace("'", '"'))
                scores = json.loads(row[4])
            except Exception as e:
                raise ValueError(f"Failed parsing CSV row {idx}: {row}\n{e}")

            csv_data.append({
                "row_index": idx,
                "time": time,
                "speaker": speaker,
                "text": text,
                "emotions": emotions,
                "scores": scores
            })

    # --- Build lookup maps ---
    def make_key(time, speaker, text):
        return (time, speaker, text)

    json_map = {}
    for i, entry in enumerate(json_data):
        key = make_key(entry.get("time", "").strip(),
                       entry.get("speaker", "").strip(),
                       entry.get("text", "").strip())
        json_map[key] = {"index": i, "entry": entry}

    csv_map = {}
    for r in csv_data:
        key = make_key(r["time"], r["speaker"], r["text"])
        csv_map[key] = r

    # --- Pre-check counts ---
    json_count = len(json_data)
    csv_count = len(csv_data)
    print(f"[Count] JSON entries: {json_count}, CSV rows: {csv_count}")
    if json_count == csv_count:
        print("[Count] OK: counts match.")
    else:
        print("[Count] WARNING: counts differ.")

    # --- Mismatch checks ---
    missing_in_csv = []
    extra_in_csv = []
    for key, meta in json_map.items():
        if key not in csv_map:
            i = meta["index"]
            time, speaker, text = key
            print(f"[Mismatch JSON→CSV] JSON entry {i} not found in CSV: {time} {speaker} {text[:60]}...")
            missing_in_csv.append(i)
    for key, meta in csv_map.items():
        if key not in json_map:
            r = meta["row_index"]
            time, speaker, text = key
            print(f"[Mismatch CSV→JSON] CSV row {r} not found in JSON: {time} {speaker} {text[:60]}...")
            extra_in_csv.append(r)

    # --- Build results ---
    results = []
    total_neutral_entries = 0
    entries_with_common_emotion = 0
    entries_with_emotions_in_both = 0
    total_common_basic_emotions = 0
    entries_with_basic_emotion_json_only = 0
    entries_with_basic_emotion_csv_only = 0
    entries_with_opposite_emotion = 0

    all_basic_emotions = [
        "joy", "anger", "fear", "sadness", "disgust", "surprise", "trust", "anticipation"
    ]
    emotion_common_counts = {emo: 0 for emo in all_basic_emotions}  # initialize with 0

    opposite_pairs = {
        "joy": "sadness",
        "sadness": "joy",
        "trust": "disgust",
        "disgust": "trust",
        "fear": "anger",
        "anger": "fear",
        "surprise": "anticipation",
        "anticipation": "surprise"
    }

    # Use sorted names to match what we generate in the loop
    opposite_counts = {
        "-".join(sorted(["joy", "sadness"])): 0,
        "-".join(sorted(["trust", "disgust"])): 0,
        "-".join(sorted(["fear", "anger"])): 0,
        "-".join(sorted(["surprise", "anticipation"])): 0
    }


    for i, json_entry in enumerate(json_data):
        time = json_entry.get("time", "").strip()
        speaker = json_entry.get("speaker", "").strip()
        text = json_entry.get("text", "").strip()
        key = make_key(time, speaker, text)
        if key not in csv_map:
            continue

        json_emotions = {
            "word_count": json_entry.get("word_count", 0),
            "stop_word_count": json_entry.get("stop_word_count", 0),
            "occurrences": json_entry.get("occurrences", []),
            "occurrences_count": json_entry.get("occurrences_count", 0),
            "basic_emotions": [],
            "combined_emotions": json_entry.get("combined_emotions", [])
        }

        # Merge basic emotions with computed values
        base_emotions = {}
        for key_name, value in json_entry.items():
            if key_name.endswith("-NRC-Emotion-Intensity-Lexicon-v1"):
                emotion_name = key_name.replace("-NRC-Emotion-Intensity-Lexicon-v1", "")
                base_emotions.setdefault(emotion_name, {})["value"] = value
            elif key_name.endswith("_computed"):
                emotion_name = key_name.replace("_computed", "").replace("-NRC-Emotion-Intensity-Lexicon-v1", "")
                base_emotions.setdefault(emotion_name, {})["computed_value"] = value
        for emotion_name, vals in base_emotions.items():
            json_emotions["basic_emotions"].append({
                "emotion": emotion_name,
                "value": vals.get("value"),
                "computed_value": vals.get("computed_value")
            })

        # JSON emotions above threshold
        json_basic_emotions_above_threshold = []
        for e in json_emotions["basic_emotions"]:
            if e.get("computed_value") is not None and e["computed_value"] >= json_threshold:
                json_basic_emotions_above_threshold.append(e)

        # CSV emotions above threshold
        match = csv_map[key]
        csv_emotions_above_threshold = []
        has_neutral_above_threshold = False
        for emo, score in zip(match["emotions"], match["scores"]):
            if score >= csv_threshold:
                csv_emotions_above_threshold.append({"emotion": emo, "score": score})
                if emo.lower() == "neutral":
                    has_neutral_above_threshold = True

        if has_neutral_above_threshold:
            total_neutral_entries += 1

        # --- Common emotion check ---
        json_basic_names = {e["emotion"] for e in json_basic_emotions_above_threshold}
        csv_basic_names = {c["emotion"] for c in csv_emotions_above_threshold}

        if json_basic_names:
            entries_with_basic_emotion_json_only += 1
        if csv_basic_names:
            entries_with_basic_emotion_csv_only += 1

        if json_basic_names and csv_basic_names:
            entries_with_emotions_in_both += 1

        common = json_basic_names & csv_basic_names

        # Check for opposite emotions only if both systems found emotions but no common ones
        found_opposite_in_entry = False
        for emo in json_basic_names:
            if emo in opposite_pairs:
                opposite = opposite_pairs[emo]
                if opposite in csv_basic_names:
                    pair_name = "-".join(sorted([emo, opposite]))
                    opposite_counts[pair_name] += 1
                    found_opposite_in_entry = True

        if found_opposite_in_entry:
            entries_with_opposite_emotion += 1

        if common:
            entries_with_common_emotion += 1
            total_common_basic_emotions += len(common)

        for emo in common:
            if emo.lower() in emotion_common_counts:
                emotion_common_counts[emo.lower()] += 1

        results.append({
            "time": time,
            "speaker": speaker,
            "text": text,
            "json_emotions": json_emotions,
            "csv_emotions_above_threshold": csv_emotions_above_threshold
        })

    # --- Save output JSON ---
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    # --- Save TXT report ---
    total_entries = len(results)

    total_opposites = sum(opposite_counts.values())

    with open(txt_report_file, 'w', encoding='utf-8') as f:
        f.write(f"LLM threshold: {csv_threshold}\n")
        f.write(f"System threshold: {json_threshold}\n")
        f.write(f"Total entries: {total_entries}\n")

        def pct(x):
            return f"({(x / total_entries * 100):.2f}%)" if total_entries > 0 else "(0%)"

        f.write(
            f"Entries with at least one basic emotion (System): {entries_with_basic_emotion_json_only} {pct(entries_with_basic_emotion_json_only)}\n")
        f.write(
            f"Entries with at least one basic emotion above threshold (LLM): {entries_with_basic_emotion_csv_only} {pct(entries_with_basic_emotion_csv_only)}\n")
        f.write(
            f"Entries with at least one basic emotion in both System and LLM: {entries_with_emotions_in_both} {pct(entries_with_emotions_in_both)}\n")
        f.write(
            f"Entries with at least one common basic emotion in both System and LLM: {entries_with_common_emotion} {pct(entries_with_common_emotion)}\n")

        f.write(f"Common basic emotions found in both System and LLM (total: {total_common_basic_emotions}):\n")
        for emo in all_basic_emotions:
            f.write(f"  {emo}: {emotion_common_counts[emo]}\n")

        f.write(
            f"Entries with at least one opposite basic emotion in both System and LLM: "
            f"{entries_with_opposite_emotion} {pct(entries_with_opposite_emotion)}\n"
        )

        f.write(f"Opposite emotions found by both systems (total: {total_opposites}):\n")
        for pair, count in opposite_counts.items():
            f.write(f"  {pair}: {count}\n")

        f.write(
            f"Entries with 'neutral' emotion above threshold (LLM): {total_neutral_entries} {pct(total_neutral_entries)}\n")


    # --- Final mismatch summary ---
    if not missing_in_csv and not extra_in_csv:
        print("No mismatches found.")
    else:
        if missing_in_csv:
            print(f"Total JSON→CSV mismatches: {len(missing_in_csv)}")
        if extra_in_csv:
            print(f"Total CSV→JSON mismatches: {len(extra_in_csv)}")

    print(f"Comparison complete. Output saved to {output_file}")
    print(f"Stats report saved to {txt_report_file}")


if __name__ == "__main__":
    json_file = "a11transscript_cm_combined_annotated.json"
    csv_file = "apollo-11-cm-basic-emotion-classification_0_4914_v2.csv"
    output_file = "comparison_Apollo-11-cm.json"
    txt_report_file = "comparison_stats_Apollo-11-cm.txt"

    #json_file = "a11transcript_tec_combined_annotated.json"
    #csv_file = "apollo-11-tec-basic-emotion-classification_0_8449.csv"
    #output_file = "comparison_Apollo-11-tec.json"
    #txt_report_file = "comparison_stats_Apollo-11-tec.txt"

    csv_threshold = 0.9
    json_threshold = 0.9

    compare_emotions(json_file, csv_file, output_file, txt_report_file, csv_threshold, json_threshold)
