import os
import json
import re
import math
from collections import defaultdict
import nltk
from nltk.corpus import stopwords

# ──────────────────────────────────────────────────────────────────────────────
#  Utility helpers
# ──────────────────────────────────────────────────────────────────────────────
def clean_word(word: str) -> str:
    """Lower‑case and strip punctuation."""
    import string
    return word.lower().translate(str.maketrans("", "", string.punctuation))


def load_genre_words(genre_folder: str) -> dict:
    """Load basic‑emotion word lists located in *genre_folder*."""
    genre_words = defaultdict(list)
    for fname in os.listdir(genre_folder):
        if not fname.endswith(".txt"):
            continue
        path = os.path.join(genre_folder, fname)
        with open(path, encoding="utf‑8") as fh:
            for line in fh:
                parts = line.strip().split()
                if len(parts) < 2:
                    continue
                word = parts[0].lower().rstrip(",:;.")
                try:
                    score = float(parts[1])
                    genre_words[word].append((score, fname[:-4]))  # strip .txt
                except ValueError:
                    continue
    return genre_words


def load_combined_emotions_with_scores(folder: str):
    """Load complex‑emotion prototipi (Title / Result blocks)."""
    res = []
    for fname in os.listdir(folder):
        if not fname.endswith(".txt"):
            continue
        with open(os.path.join(folder, fname), encoding="utf‑8") as fh:
            txt = fh.read()
        title_m = re.search(r"Title:\s*(.+)", txt)
        result_m = re.search(r"Result:\s*(\{.*?\})", txt, re.DOTALL)
        if not (title_m and result_m):
            continue
        try:
            data = json.loads(result_m.group(1))
            words = {k.lower(): v for k, v in data.items() if not k.startswith("@")}
            res.append((title_m.group(1).strip(), words))
        except json.JSONDecodeError:
            print(f"⚠️ malformed JSON in {fname}")
    return res


# weighting function used everywhere
def compute_function_for_basics_and_complex_emotions(
    score_sum: float, word_count: int, stop_word_count: int, print_result: bool = True
):
    if not print_result:
        return None
    #denominator = math.sqrt(math.sqrt(word_count - stop_word_count))
    denominator = math.sqrt(word_count - stop_word_count)
    #denominator = word_count - stop_word_count
    # if denominator <= 1: #check denominator in order to avoid ZeroDivisionError
    if denominator == 0:  # check denominator in order to avoid ZeroDivisionError
        return round(score_sum / word_count, 4) if word_count > 0 else 0.0
    return round(score_sum / denominator, 4) if word_count > 0 else 0.0
    # return round(score_sum / math.log(denominator, 10), 4) if word_count > 0 else 0.0


# ──────────────────────────────────────────────────────────────────────────────
#  Core JSON annotator
# ──────────────────────────────────────────────────────────────────────────────
def annotate_json_with_all(
    json_in: str,
    json_out: str,
    genre_words: dict,
    emotion_folder: str,
    threshold: float,
    ignore_words: set,
    hide_zero_basics: bool,
):
    """Add occurrences, basic & complex emotion scores to every entry."""
    with open(json_in, encoding="utf‑8") as fh:
        data = json.load(fh)

    complex_defs = load_combined_emotions_with_scores(emotion_folder)
    all_genres = sorted({g for lst in genre_words.values() for _, g in lst})
    stops = set(stopwords.words("english"))

    matched_word_total = 0
    genre_hit_total = 0

    for entry in data:
        text = entry.get("text", "")
        raw_words = re.sub(r"(\.\s*){2,}", " ", text) \
            .replace("...", " ").replace("- -", " ").replace("-", " ") \
            .replace(",", " ").split()
        cleaned = [clean_word(w) for w in raw_words]

        # stop‑word statistics
        stop_cnt = sum(1 for w in cleaned if w in stops)
        entry["word_count"] = len(raw_words)
        entry["stop_word_count"] = stop_cnt

        # basic‑emotion matching
        occurrences, genre_scores = [], defaultdict(float)
        for raw, cln in zip(raw_words, cleaned):
            if cln in genre_words and cln not in ignore_words:
                valid_scores = [s for s, _ in genre_words[cln] if s >= threshold]
                if valid_scores:
                    occurrences.append(cln)
                    matched_word_total += 1
                    genre_hit_total += len(valid_scores)
                    for s, g in genre_words[cln]:
                        if s >= threshold:
                            genre_scores[g] += s

        entry["occurrences"] = occurrences
        entry["occurrences_count"] = len(occurrences)

        # add basic sums & computed
        for genre in all_genres:
            total = round(genre_scores[genre], 4)
            comp  = compute_function_for_basics_and_complex_emotions(
                total, entry["word_count"], stop_cnt
            )
            if hide_zero_basics and total == 0 and comp == 0:
                continue
            entry[genre]           = total
            entry[f"{genre}_computed"] = comp

        # complex emotions
        twords = set(cleaned) - ignore_words
        complex_hits = []
        for title, ewords in complex_defs:
            matched = [
                {
                    "word": w,
                    "score": sc,
                    "computed_value": compute_function_for_basics_and_complex_emotions(
                        sc, entry["word_count"], stop_cnt
                    ),
                }
                for w, sc in ewords.items()
                if w in twords and sc >= threshold
            ]
            if matched:
                complex_hits.append({"emotion": title, "matched_words": matched})
        entry["combined_emotions"] = sorted(complex_hits, key=lambda x: x["emotion"])

    # write annotated JSON
    with open(json_out, "w", encoding="utf‑8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)

    return matched_word_total, genre_hit_total, len(data)


# ──────────────────────────────────────────────────────────────────────────────
#  Speaker‑level aggregation
# ──────────────────────────────────────────────────────────────────────────────
def summarize_speaker_emotions(annotated_path, genre_words, out_path):
    with open(annotated_path, encoding="utf‑8") as fh:
        data = json.load(fh)

    all_genres = sorted({g for lst in genre_words.values() for _, g in lst})
    agg = {}

    for entry in data:
        spk = entry.get("speaker", "Unknown")
        agg.setdefault(
            spk,
            dict(
                speaker=spk,
                total_words=0,
                total_stop_words=0,
                total_matches=0,
                total_entries=0,
                basic_emotions=defaultdict(float),
                complex_emotions=defaultdict(float),
            ),
        )
        a = agg[spk]
        a["total_words"] += entry["word_count"]
        a["total_stop_words"] += entry["stop_word_count"]
        a["total_matches"] += entry["occurrences_count"]
        a["total_entries"] += 1
        for g in all_genres:
            a["basic_emotions"][g] += entry.get(g, 0.0)
        for c in entry["combined_emotions"]:
            for w in c["matched_words"]:
                a["complex_emotions"][c["emotion"]] += w["score"]

    # flatten to list
    out = []
    for spk, val in agg.items():
        rec = dict(
            speaker=spk,
            total_words=val["total_words"],
            total_stop_words=val["total_stop_words"],
            total_matches=val["total_matches"],
            total_entries=val["total_entries"],
        )
        for g, s in val["basic_emotions"].items():
            rec[f"{g}_sum"] = round(s, 4)
            rec[f"{g}_computed"] = compute_function_for_basics_and_complex_emotions(
                s, val["total_words"], val["total_stop_words"]
            )
        for c, s in val["complex_emotions"].items():
            rec[f"{c}_sum"] = round(s, 4)
            rec[f"{c}_computed"] = compute_function_for_basics_and_complex_emotions(
                s, val["total_words"], val["total_stop_words"]
            )
        out.append(rec)

    with open(out_path, "w", encoding="utf‑8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)


# ──────────────────────────────────────────────────────────────────────────────
#  JSON sorter (by highest *computed* basic emotion)
# ──────────────────────────────────────────────────────────────────────────────
def sort_json_by_max_computed(input_path, output_path):
    import json

    with open(input_path, encoding="utf-8") as fh:
        data = json.load(fh)

    # Collect all unique _computed keys from all entries
    comp_keys = sorted({
        k for entry in data
        for k in entry
        if k.endswith("_computed") and isinstance(entry[k], (int, float))
    })

    if not comp_keys:
        raise ValueError("No '_computed' fields found in the data. Sorting not possible.")

    # Sort using max of the _computed values (safe fallback)
    data.sort(
        key=lambda e: max([e.get(k, 0.0) for k in comp_keys] or [0.0]),
        reverse=True
    )

    with open(output_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)



def extract_combined_only(input_json_path: str, output_json_path: str) -> int:
    """Write a file that contains ONLY the entries that have at least one combined emotion.
       Returns the number of such entries."""
    with open(input_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    combined_entries = [e for e in data if e.get("combined_emotions")]
    with open(output_json_path, "w", encoding="utf-8") as out:
        json.dump(combined_entries, out, indent=2, ensure_ascii=False)

    return len(combined_entries)
# ──────────────────────────────────────────────────────────────────────────────
#  MAIN
# ──────────────────────────────────────────────────────────────────────────────
def main():
    # paths ───────────────────────────────────────────────────────────────────
    genre_folder          = "genres"
    emotion_folder        = "prototipi_14_termini"
    json_input_path       = "Transcript_TEC_Apollo_11/a11transcript_tec_cleaned.json"

    json_combined_out     = "a11transcript_tec_combined_annotated.json"
    json_sorted_out       = "a11transcript_tec_combined_sorted_by_computed.json"
    combined_only_json    = "a11transcript_tec_combined_entries_only.json"
    speaker_summary_json  = "a11transcript_tec_speaker_summary.json"

    # parameters ──────────────────────────────────────────────────────────────
    threshold       = 0.0
    ignore_words = {"ill", "rot", "buzz", "pressure", "time", "procedure", "depression", "eagle", "battery", "vent"}          # add any to exclude
    #ignore_words = {"ill", "rot", "buzz", "pressure"}  # add any to exclude
    hide_zero_basic = True           # skip 0‑score basics in output JSON

    # sanity checks
    if not os.path.isdir(genre_folder):
        print("❌ genre folder missing"); return
    if not os.path.isdir(emotion_folder):
        print("❌ emotion folder missing"); return
    if not os.path.isfile(json_input_path):
        print("❌ input JSON missing"); return

    genre_words = load_genre_words(genre_folder)

    # 1️⃣ annotate every entry -------------------------------------------------
    mw_total, gh_total, entry_cnt = annotate_json_with_all(
        json_input_path,
        json_combined_out,
        genre_words,
        emotion_folder,
        threshold,
        ignore_words,
        hide_zero_basic,
    )
    print("✔ combined annotated JSON written")

    # reload for quick stats
    with open(json_combined_out, encoding="utf‑8") as fh:
        annotated = json.load(fh)

    basic_entries   = sum(1 for e in annotated if e["occurrences"])
    complex_entries = sum(1 for e in annotated if e["combined_emotions"])

    # 2️⃣ optional extras ------------------------------------------------------
    sort_json_by_max_computed(json_combined_out, json_sorted_out)
    print("✔ sorted JSON written")

    summarize_speaker_emotions(json_combined_out, genre_words, speaker_summary_json)

    extract_combined_only(json_combined_out, combined_only_json)

    # 3️⃣ console summary ------------------------------------------------------
    print("\n" + "+" * 80)
    print(f"+++ {mw_total} MATCHED WORD OCCURRENCES FOUND WITH A THRESHOLD OF {threshold} +++")
    print(f"+++ {gh_total} TOTAL GENRE HITS FOUND WITH A THRESHOLD OF {threshold} +++")
    print(f"+++ {entry_cnt} TOTAL ENTRIES PROCESSED FROM INPUT JSON +++")
    print(f"+++ {basic_entries} ENTRIES WITH AT LEAST ONE BASIC EMOTION +++")
    print(f"+++ {complex_entries} ENTRIES WITH AT LEAST ONE COMPLEX EMOTION +++")
    print("+" * 80 + "\n")


if __name__ == "__main__":
    main()
