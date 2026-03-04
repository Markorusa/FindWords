# =============================================================================
# TXT‑ONLY ANALYSIS TOOL  •  writes response_findWords.txt
# =============================================================================
import os, re, string, math, json
from collections import Counter, defaultdict
import nltk; nltk.download('stopwords', quiet=True)
from nltk.corpus import stopwords

# ---------- helpers ----------------------------------------------------------
def clean_word(w: str) -> str:
    return w.lower().translate(str.maketrans('', '', string.punctuation))


def load_genre_words(folder: str):
    out = defaultdict(list)
    for fn in os.listdir(folder):
        fp = os.path.join(folder, fn)
        if not (os.path.isfile(fp) and fn.endswith('.txt')):
            continue
        with open(fp, encoding='utf-8') as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) < 2:
                    continue
                try:
                    out[parts[0].lower()].append((float(parts[1]), fn[:-4]))
                except ValueError:
                    pass
    return out


def load_combined_emotions(folder: str):
    combos = []
    for fn in os.listdir(folder):
        fp = os.path.join(folder, fn)
        if not (os.path.isfile(fp) and fn.endswith('.txt')):
            continue
        with open(fp, encoding='utf-8') as f:
            txt = f.read()
        title_m  = re.search(r'Title:\s*(.+)', txt)
        result_m = re.search(r'Result:\s*(\{.*?})', txt, re.S)
        if not result_m:
            continue
        try:
            words = {k.lower(): v for k, v in
                     json.loads(result_m.group(1)).items()
                     if not k.startswith('@')}
        except json.JSONDecodeError:
            continue
        combos.append((title_m.group(1).strip() if title_m else 'Unknown', words))
    return combos


def count_matching_word_frequencies(lines, genre_words, thr, ignore):
    counter = Counter()
    for ln in lines:
        for raw in ln.split():
            w = clean_word(raw)
            if w in genre_words and w not in ignore:
                if any(s >= thr for s, _ in genre_words[w]):
                    counter[w] += 1
    return counter.most_common()


def find_matching_words(lines, genre_words, thr, ignore):
    out, by_line = [], {}
    for idx, ln in enumerate(lines, 1):
        for raw in ln.split():
            w = clean_word(raw)
            if w in genre_words and w not in ignore:
                for sc, g in genre_words[w]:
                    if sc >= thr:
                        entry = f"{raw} {sc} - {g} - line {idx}"
                        out.append((idx, entry))
                        by_line.setdefault(idx, []).append(entry)
    return sorted(out), by_line


def find_symbol_lines(lines, symbols):
    d, total = {}, 0
    for idx, ln in enumerate(lines, 1):
        cnt = sum(ln.count(s) for s in symbols)
        if cnt:
            d[idx] = (cnt, ln.rstrip())
            total += cnt
    return d, total


def find_hot_zones(hits_by_line, n_lines, win, top_n):
    if top_n == 0:
        return []
    zones = []
    for s in range(1, n_lines - win + 2):
        e = s + win
        entries = []
        for ln in range(s, e):
            entries.extend(hits_by_line.get(ln, []))
        zones.append((len(entries), s, e, entries))
    zones.sort(key=lambda x: (-x[0], x[1]))
    taken, used = [], set()
    for hits, s, e, ents in zones:
        if len(taken) >= top_n:
            break
        if len(set(range(s, e)) & used) / win > 0.5:
            continue
        taken.append((hits, s, e, ents))
        used.update(range(s, e))
    return taken


def write_sep(fp):
    fp.write("\n" * 4 + "-" * 100 + "\n" + "-" * 100 + "\n" + "\n" * 4)


# ---------- main -------------------------------------------------------------
def main():
    # -------- paths / parameters --------------------------------------------
    transcript_txt = "a11transscript_cm.txt"
    genre_folder   = "genres"
    emotion_folder = "prototipi_14_termini"

    output_report  = "response_findWords.txt"

    threshold      = 0.0
    ignore_words   = {"ill", "rot", "buzz"}
    symbols        = ["!"]
    window_size    = 100
    top_n          = 5

    PRINT_SEC1 = PRINT_SEC2 = PRINT_SEC3 = PRINT_SEC4 = PRINT_SEC5 = True
    # ------------------------------------------------------------------------

    if not os.path.isfile(transcript_txt):
        raise FileNotFoundError(transcript_txt)
    if not os.path.isdir(genre_folder):
        raise FileNotFoundError(genre_folder)

    genre_words   = load_genre_words(genre_folder)
    comb_emotions = load_combined_emotions(emotion_folder)

    with open(transcript_txt, encoding="utf-8") as f:
        lines = f.readlines()

    matches, hits_by_line  = find_matching_words(lines, genre_words, threshold, ignore_words)
    symbol_lines, sym_tot  = find_symbol_lines(lines, symbols)
    hot_zones              = find_hot_zones(hits_by_line, len(lines), window_size, top_n)
    freq_list              = count_matching_word_frequencies(lines, genre_words, threshold, ignore_words)

    # ------------ combined‑emotion scan (SECTION 5) -------------------------
    entry_basic = entry_complex = 0
    emo_counter = Counter()

    for ln_txt in lines:
        words = [clean_word(w) for w in ln_txt.split()]
        if any(w in genre_words and w not in ignore_words for w in words):
            entry_basic += 1

        found = False
        for title, emo_dict in comb_emotions:
            if any(w in emo_dict and emo_dict[w] >= threshold and w not in ignore_words for w in words):
                emo_counter[title] += 1
                found = True
        if found:
            entry_complex += 1

    # ------------- global counters -----------------------------------------
    matched_word_count = len(matches)
    total_genre_hits   = sum(len(v) for v in hits_by_line.values())
    n_lines            = len(lines)

    # ------------- write report --------------------------------------------
    with open(output_report, "w", encoding="utf-8") as rpt:
        rpt.write(f"+++ {matched_word_count} MATCHED WORD OCCURRENCES FOUND WITH A THRESHOLD OF {threshold} +++\n")
        rpt.write(f"+++ {total_genre_hits} TOTAL GENRE HITS FOUND WITH A THRESHOLD OF {threshold} +++\n\n")
        rpt.write(f"+++ {n_lines} TOTAL ENTRIES PROCESSED FROM INPUT TXT +++\n")
        rpt.write(f"+++ {entry_basic} ENTRIES WITH AT LEAST ONE BASIC EMOTION +++\n")
        rpt.write(f"+++ {entry_complex} ENTRIES WITH AT LEAST ONE COMBINED EMOTION +++\n\n\n")

        # -------- SECTION 1‑4 (same as before) -----------------------------
        if PRINT_SEC1:
            rpt.write(f"+++ SECTION 1: Lines with MATCHING WORDS and SYMBOLS ({''.join(symbols)}) +++\n")
            rpt.write(f"Total symbol occurrences: {sym_tot}\n")
            rpt.write(f"Lines with at least one symbol: {len(symbol_lines)}\n")
            rpt.write(f"Lines with both matches and symbols: {len(set(hits_by_line) & set(symbol_lines))}\n\n")
            for ln in sorted(set(hits_by_line) & set(symbol_lines)):
                rpt.write(f"{ln}: {lines[ln-1].rstrip()}\n")
            write_sep(rpt)

        if PRINT_SEC2:
            rpt.write(f"+++ SECTION 2: Top {top_n} Hot Zones (windows of {window_size} lines) +++\n\n")
            for i, (hits, s, e, ents) in enumerate(hot_zones, 1):
                rpt.write(f"Zone {i} (lines {s}-{e-1}): {hits} hits\n")
                for ent in ents:
                    rpt.write("  " + ent + "\n")
                rpt.write("\n")
            write_sep(rpt)

        if PRINT_SEC3:
            rpt.write("+++ SECTION 3: All Matching Words +++\n\n")
            for _, ent in matches:
                rpt.write(ent + "\n")
            write_sep(rpt)

        if PRINT_SEC4:
            rpt.write("+++ SECTION 4: Matching Word Frequency Count +++\n\n")
            for wd, cnt in freq_list:
                rpt.write(f"{wd}: {cnt} occurrence(s)\n")
            write_sep(rpt)

        if PRINT_SEC5:
            rpt.write("+++ SECTION 5: Combined Emotion Analysis +++\n\n")
            rpt.write(f"Total lines with at least one combined emotion: {entry_complex}\n\n")
            rpt.write("Emotion types found and their counts:\n")
            for emo, cnt in emo_counter.most_common():
                rpt.write(f"  {emo}: {cnt}\n")

# ---------------------------------------------------------------------------
if __name__ == "__main__":
    main()
