"""
Liest eine neue Vokabeldatei, ermittelt alle Kanji, die noch NICHT im Lexikon stehen,
fügt diese dem Lexikon mit leerer Bedeutung hinzu und gibt nur diese neuen
Schriftzeichen als Datei aus (Format wie Kanji-Trenner: Kanji, Lesung, Bedeutung, Wort, Wortbedeutung).
Ausgabedatei: Neue_Schriftzeichen_[Datum].txt
"""
import argparse
from datetime import datetime
from pathlib import Path

from kanji_trenner import (
    detect_german_meaning,
    extract_kanji,
    get_kanji_readings,
    is_kanji,
)


def read_lexikon_kanji(lexikon_path: Path) -> set[str]:
    """Liest alle Kanji aus der ersten Spalte des Lexikons (bekannte Zeichen)."""
    known: set[str] = set()
    if not lexikon_path.exists():
        return known
    with lexikon_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            parts = line.rstrip("\n").split("\t")
            if parts:
                kanji = parts[0].strip()
                if kanji:
                    known.add(kanji)
    return known


def process_new_vocab(
    input_path: Path,
    lexikon_path: Path,
    output_path: Path,
) -> None:
    known_kanji = read_lexikon_kanji(lexikon_path)
    new_entries: list[tuple[str, str, str, str]] = []  # kanji, reading, word, german_word
    written_kanji: set[str] = set()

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
                if kj in known_kanji:
                    continue

                reading = kanji_to_reading.get(kj, "")
                new_entries.append((kj, reading, word, german_word))
                written_kanji.add(kj)
                known_kanji.add(kj)

    if not new_entries:
        print("Keine neuen Schriftzeichen – alle Kanji stehen bereits im Lexikon.")
        return

    # Lexikon um neue Kanji erweitern (Bedeutung leer)
    with lexikon_path.open("a", encoding="utf-8", newline="\n") as f_lex:
        for kj, _, _, _ in new_entries:
            f_lex.write(f"{kj}\t\n")

    # Ausgabedatei: nur neue Schriftzeichen im Kanji-Trenner-Format (5 Spalten, Bedeutung leer)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="\n") as fout:
        for kj, reading, word, german_word in new_entries:
            fout.write(f"{kj}\t{reading}\t\t{word}\t{german_word}\n")

    print(f"Neue Schriftzeichen: {len(new_entries)}")
    print(f"Lexikon ergänzt: {lexikon_path}")
    print(f"Ausgabe: {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Neue Vokabeldatei einlesen, neue Kanji ins Lexikon eintragen (Bedeutung leer) "
            "und nur diese als Neue_Schriftzeichen_Datum.txt ausgeben."
        )
    )
    parser.add_argument(
        "eingabe",
        type=Path,
        nargs="?",
        default=None,
        help="Neue Vokabeldatei (gleiches Format wie Japanisch-Vokabeln-Preply.txt)",
    )
    parser.add_argument(
        "-k",
        "--lexikon",
        type=Path,
        default=Path("kanji_lexikon.txt"),
        help="Pfad zum Kanji-Lexikon (Standard: kanji_lexikon.txt)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Ausgabedatei (Standard: Neue_Schriftzeichen_DD-MM-YY.txt)",
    )
    args = parser.parse_args()

    if args.eingabe is None:
        parser.error("Bitte eine Eingabedatei angeben: python neue_schriftzeichen.py <Neue_Vokabeln.txt>")
    if not args.eingabe.exists():
        raise SystemExit(f"Eingabedatei nicht gefunden: {args.eingabe}")

    if args.output is None:
        datum = datetime.now().strftime("%d-%m-%y")
        args.output = Path(__file__).parent / f"Neue_Schriftzeichen_{datum}.txt"

    process_new_vocab(args.eingabe, args.lexikon, args.output)


if __name__ == "__main__":
    main()
