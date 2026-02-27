import argparse
from pathlib import Path


def is_kanji(char: str) -> bool:
    """Prüft, ob ein Zeichen ein CJK-Kanji ist."""
    if not char:
        return False
    code = ord(char)
    # Basis-CJK + Erweiterung A
    return (0x4E00 <= code <= 0x9FFF) or (0x3400 <= code <= 0x4DBF)


def extract_kanji(word: str) -> list[str]:
    """Extrahiert alle Kanji eines Wortes in Original-Reihenfolge (ohne Duplikate)."""
    seen = set()
    result: list[str] = []
    for ch in word:
        if is_kanji(ch) and ch not in seen:
            seen.add(ch)
            result.append(ch)
    return result


def segment_morae(reading: str) -> list[str]:
    """Zerlegt eine Kana-Lesung in Morae (z.B. きゅう -> [きゅ, う])."""
    if not reading:
        return []
    small = "ゃゅょぁぃぅぇぉ"  # kombiniert mit vorherigem Zeichen
    morae: list[str] = []
    for c in reading:
        if c in small and morae:
            morae[-1] += c
        else:
            morae.append(c)
    return morae


def _partitions(total: int, n: int) -> list[list[int]]:
    """Alle Aufteilungen von total in n positive Summanden."""
    if n == 1:
        return [[total]] if total >= 1 else []
    result: list[list[int]] = []
    for first in range(1, total - n + 2):
        for rest in _partitions(total - first, n - 1):
            result.append([first] + rest)
    return result


def _best_partition(total: int, n: int) -> list[int]:
    """Wählt eine Aufteilung, die 1–2 Morae pro Kanji bevorzugt (typisch für On-Lesungen)."""
    candidates = _partitions(total, n)
    if not candidates:
        return [total] if n == 1 else []
    def score(p: list[int]) -> tuple[int, int]:
        # Bevorzuge 1–2 pro Teil; dann möglichst gleiche Längen
        good = sum(1 for x in p if 1 <= x <= 2)
        max_len = max(p)
        return (good, -max_len)
    return max(candidates, key=score)


def get_kanji_readings(word: str, full_reading: str) -> dict[str, str]:
    """
    Ermittelt die Lesung pro Kanji aus Wort und Gesamtlesung.
    full_reading = Spalte 2 der Vokabeldatei (Kana für das ganze Wort).
    """
    if not full_reading or not word:
        return {}
    morae_list = segment_morae(full_reading.strip())
    if not morae_list:
        return {}
    chars_info = [(c, is_kanji(c)) for c in word]
    num_kana = sum(1 for _, k in chars_info if not k)
    num_kanji = sum(1 for _, k in chars_info if k)
    morae_for_kanji = len(morae_list) - num_kana
    if morae_for_kanji <= 0 or num_kanji == 0:
        return {}
    partition = _best_partition(morae_for_kanji, num_kanji)
    if len(partition) != num_kanji:
        return {}
    kanji_list = [c for c, k in chars_info if k]
    readings: list[str] = []
    morae_idx = 0
    for (char, is_k) in chars_info:
        if not is_k:
            morae_idx += 1
            continue
        count = partition[len(readings)]
        part = "".join(morae_list[morae_idx : morae_idx + count])
        readings.append(part)
        morae_idx += count
    return dict(zip(kanji_list, readings))


def detect_german_meaning(columns: list[str]) -> str:
    """
    Versucht, die deutsche Bedeutungs-Spalte zu finden.

    Typische Struktur deiner Datei:
    - col0: japanisches Wort (Kanji + ggf. Okurigana / Kana)
    - col1: Lesung (Kana) – manchmal leer
    - col2: deutsche Bedeutung
    - col3: Beispielsatz (optional)
    """
    cols = [c.strip() for c in columns]
    if not cols:
        return ""

    if len(cols) >= 3 and cols[2]:
        return cols[2]

    for c in cols[1:]:
        if c:
            return c

    return ""


def build_kanji_meaning_from_vocab(input_path: Path) -> dict[str, str]:
    """
    Baut ein Kanji->deutsche Bedeutung-Lexikon aus der Vokabelliste auf Basis
    von Einträgen, bei denen das japanische Wort genau EIN Kanji-Zeichen ist.
    """
    mapping: dict[str, str] = {}

    with input_path.open("r", encoding="utf-8") as fin:
        for line in fin:
            if not line.strip() or line.lstrip().startswith("#"):
                continue

            columns = line.rstrip("\n").split("\t")
            if not columns:
                continue

            word = columns[0].strip()
            if not word:
                continue

            german = detect_german_meaning(columns)
            if not german:
                continue

            kanji_chars = extract_kanji(word)

            if len(kanji_chars) == 1 and len(word) == 1:
                k = kanji_chars[0]
                if k not in mapping:
                    mapping[k] = german

    return mapping


def load_manual_kanji_lexikon(path: Path) -> dict[str, str]:
    """
    Liest optional eine zusätzliche Datei 'kanji_lexikon.txt' o.Ä. ein.

    Format pro Zeile:
        漢<TAB>deutsche Bedeutung

    Zeilen, die mit '#' beginnen, werden ignoriert.
    """
    mapping: dict[str, str] = {}
    if not path.exists():
        return mapping

    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            parts = line.rstrip("\n").split("\t")
            if not parts:
                continue
            kanji = parts[0].strip()
            meaning = parts[1].strip() if len(parts) >= 2 else ""
            if kanji:
                mapping[kanji] = meaning

    return mapping


def process_file(
    input_path: Path,
    output_path: Path,
    kanji_lexikon_path: Path | None = None,
) -> None:
    vocab_kanji_meanings = build_kanji_meaning_from_vocab(input_path)

    manual_lexikon: dict[str, str] = {}
    if kanji_lexikon_path is not None:
        manual_lexikon = load_manual_kanji_lexikon(kanji_lexikon_path)

    written_kanji: set[str] = set()

    with input_path.open("r", encoding="utf-8") as fin, output_path.open(
        "w", encoding="utf-8", newline="\n"
    ) as fout:
        for line in fin:
            if not line.strip() or line.lstrip().startswith("#"):
                continue

            columns = line.rstrip("\n").split("\t")
            if not columns:
                continue

            word = columns[0].strip()
            if not word:
                continue

            full_reading = (columns[1].strip() if len(columns) > 1 else "") or ""
            german_word = detect_german_meaning(columns)
            if not german_word:
                continue

            kanji_chars = extract_kanji(word)
            if not kanji_chars:
                continue

            kanji_to_reading = get_kanji_readings(word, full_reading)

            for kj in kanji_chars:
                if kj in written_kanji:
                    continue

                reading = kanji_to_reading.get(kj, "")
                if kj in manual_lexikon:
                    kanji_meaning = manual_lexikon[kj]
                elif kj in vocab_kanji_meanings:
                    kanji_meaning = vocab_kanji_meanings[kj]
                else:
                    kanji_meaning = german_word

                fout.write(f"{kj}\t{reading}\t{kanji_meaning}\t{word}\t{german_word}\n")
                written_kanji.add(kj)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Extrahiert aus einer japanischen Vokabelliste alle Kanji-Zeichen "
            "und erzeugt eine neue TXT-Datei mit fünf Spalten:\n"
            "Kanji\tLesung\tKanji-Bedeutung\tursprüngliches Wort\tdeutsche Wortbedeutung"
        )
    )
    parser.add_argument(
        "-i",
        "--input",
        type=Path,
        default=Path("Japanisch-Vokabeln-Preply.txt"),
        help="Pfad zur Eingabedatei (Standard: Japanisch-Vokabeln-Preply.txt)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("Japanisch-Vokabeln-Preply_kanji-getrennt.txt"),
        help=(
            "Pfad zur Ausgabedatei "
            "(Standard: Japanisch-Vokabeln-Preply_kanji-getrennt.txt)"
        ),
    )
    parser.add_argument(
        "-k",
        "--kanji-lexikon",
        type=Path,
        default=Path("kanji_lexikon.txt"),
        help=(
            "Pfad zum Kanji-Lexikon (Standard: kanji_lexikon.txt im aktuellen Ordner). "
            "Format: Kanji<TAB>Bedeutung oder 4 Spalten wie die Ausgabedatei."
        ),
    )

    args = parser.parse_args()

    if not args.input.exists():
        raise SystemExit(f"Eingabedatei nicht gefunden: {args.input}")

    process_file(args.input, args.output, args.kanji_lexikon)


if __name__ == "__main__":
    main()
