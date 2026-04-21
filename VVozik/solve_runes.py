from __future__ import annotations

import argparse
import csv
import itertools
from pathlib import Path


ALPHABET = "FWE"
DEPTH4_PATTERNS = ("000", "010", "111")


def load_partial_labels(train_path: Path, test_path: Path) -> tuple[dict[str, str], list[str]]:
    labels: dict[str, str] = {}

    with train_path.open(newline="") as f:
        for row in csv.DictReader(f):
            labels[row["rune"]] = row["spell"]

    test_runes: list[str] = []
    with test_path.open(newline="") as f:
        for row in csv.DictReader(f):
            rune = row["rune"]
            test_runes.append(rune)
            labels[rune] = "?"

    return labels, test_runes


def find_best_completion(partial_labels: dict[str, str]) -> tuple[dict[str, str], tuple[int, ...]]:
    fixed_assignments: dict[str, str] = {}
    ambiguous_assignments: list[tuple[str, tuple[str, ...]]] = []

    for prefix_tuple in itertools.product(ALPHABET, repeat=4):
        prefix = "".join(prefix_tuple)
        observed = "".join(partial_labels[prefix + ch] for ch in ALPHABET)
        candidates = tuple(
            pattern
            for pattern in DEPTH4_PATTERNS
            if all(a == "?" or a == b for a, b in zip(observed, pattern))
        )
        if len(candidates) == 1:
            fixed_assignments[prefix] = candidates[0]
        else:
            ambiguous_assignments.append((prefix, candidates))

    ambiguous_assignments.sort(key=lambda item: len(item[1]))
    candidate_lists = [item[1] for item in ambiguous_assignments]

    best_score: tuple[int, ...] | None = None
    best_labels: dict[str, str] | None = None

    for chosen_patterns in itertools.product(*candidate_lists):
        completed = partial_labels.copy()

        for prefix, pattern in fixed_assignments.items():
            for ch, bit in zip(ALPHABET, pattern):
                completed[prefix + ch] = bit

        for (prefix, _), pattern in zip(ambiguous_assignments, chosen_patterns):
            for ch, bit in zip(ALPHABET, pattern):
                completed[prefix + ch] = bit

        signatures: dict[str, int | tuple[object, object, object]] = {
            rune: int(label) for rune, label in completed.items()
        }
        depth_counts = [0] * 6
        depth_counts[5] = len({signatures[rune] for rune in completed})

        for depth in range(4, -1, -1):
            current: dict[str, tuple[object, object, object]] = {}
            for prefix_tuple in itertools.product(ALPHABET, repeat=depth):
                prefix = "".join(prefix_tuple)
                current[prefix] = (
                    signatures[prefix + "F"],
                    signatures[prefix + "W"],
                    signatures[prefix + "E"],
                )
            signatures.update(current)
            depth_counts[depth] = len(set(current.values()))

        score = (sum(depth_counts), *depth_counts)
        if best_score is None or score < best_score:
            best_score = score
            best_labels = completed

    if best_labels is None or best_score is None:
        raise RuntimeError("Failed to reconstruct the rune rule.")

    return best_labels, best_score


def write_answers(output_path: Path, test_runes: list[str], labels: dict[str, str]) -> None:
    with output_path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["rune", "spell"])
        for rune in test_runes:
            writer.writerow([rune, labels[rune]])


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Reconstruct the Eldoria rune rule and create answers.csv."
    )
    parser.add_argument(
        "--train",
        default="/Users/s1lm3n/Downloads/train_runes.csv",
        type=Path,
        help="Path to train_runes.csv",
    )
    parser.add_argument(
        "--test",
        default="/Users/s1lm3n/Downloads/test_runes.csv",
        type=Path,
        help="Path to test_runes.csv",
    )
    parser.add_argument(
        "--output",
        default=Path(__file__).with_name("answers.csv"),
        type=Path,
        help="Where to save answers.csv",
    )
    args = parser.parse_args()

    partial_labels, test_runes = load_partial_labels(args.train, args.test)
    completed_labels, score = find_best_completion(partial_labels)
    write_answers(args.output, test_runes, completed_labels)

    positives = sum(int(completed_labels[rune]) for rune in test_runes)
    print(f"Saved {args.output}")
    print(f"Residual complexity score: {score}")
    print(f"Positive spells in test: {positives}/{len(test_runes)}")


if __name__ == "__main__":
    main()
