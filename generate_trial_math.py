import csv
import json
from pathlib import Path

# pip install zstandard
import zstandard as zstd

UINT64_MAX = 2**64 - 1

def assert_uint64(x: int, name: str) -> None:
    if not isinstance(x, int):
        raise TypeError(f"{name} must be int, got {type(x)}")
    if x < 0 or x > UINT64_MAX:
        raise ValueError(f"{name} must fit uint64 (0..2^64-1), got {x}")

def write_jsonl(path: Path, lines: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as f:
        for obj in lines:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")

def zstd_compress_file(src: Path, dst: Path, level: int = 10) -> None:
    cctx = zstd.ZstdCompressor(level=level)
    with src.open("rb") as fin, dst.open("wb") as fout:
        fout.write(cctx.compress(fin.read()))

def main():
    out_dir = Path("trial_math")
    out_dir.mkdir(parents=True, exist_ok=True)

    mode_name = "base"
    cost = 1.0  # must be float in index.json :contentReference[oaicite:6]{index=6}

    # --- 1) Create uncompressed JSONL first (then we compress to .jsonl.zst) ---
    # Minimal requirement per outcome: id, events (list of dict), payoutMultiplier :contentReference[oaicite:7]{index=7}
    outcomes = [
        {
            "id": 1,
            "events": [{"index": 0, "type": "reveal"}, {"index": 1, "type": "finalWin", "amount": 0}],
            "payoutMultiplier": 0,
        },
        {
            "id": 2,
            "events": [{"index": 0, "type": "reveal"}, {"index": 1, "type": "finalWin", "amount": 20}],
            "payoutMultiplier": 20,
        },
        {
            "id": 3,
            "events": [{"index": 0, "type": "reveal"}, {"index": 1, "type": "finalWin", "amount": 140}],
            "payoutMultiplier": 140,
        },
    ]

    # --- 2) Create CSV lookup table with uint64 columns: simulation number, round probability, payout multiplier :contentReference[oaicite:8]{index=8}
    # round probability is an integer weight (NOT float)
    lookup_rows = [
        (1, 199895486317, 0),
        (2, 25668581149, 20),
        (3, 126752606, 140),
    ]

    # Validate 1:1 constraints
    outcome_map = {o["id"]: o for o in outcomes}
    for (sim_id, round_prob, payout) in lookup_rows:
        assert_uint64(sim_id, "simulation number")
        assert_uint64(round_prob, "round probability")
        assert_uint64(payout, "payout multiplier")

        if sim_id not in outcome_map:
            raise ValueError(f"CSV has id={sim_id} but JSONL is missing it")

        if outcome_map[sim_id]["payoutMultiplier"] != payout:
            raise ValueError(
                f"Mismatch for id={sim_id}: CSV payout={payout} != JSONL payoutMultiplier={outcome_map[sim_id]['payoutMultiplier']}"
            )

    # --- Filenames (must match index.json) ---
    books_jsonl = out_dir / f"books_{mode_name}.jsonl"
    books_zst = out_dir / f"books_{mode_name}.jsonl.zst"
    lookup_csv = out_dir / f"lookUpTable_{mode_name}_0.csv"
    index_json = out_dir / "index.json"

    # Write JSONL and compress to .jsonl.zst (zStandard required) :contentReference[oaicite:9]{index=9}
    write_jsonl(books_jsonl, outcomes)
    zstd_compress_file(books_jsonl, books_zst)

    # Write CSV (NO header required by spec; keep it simple: 3 columns only) :contentReference[oaicite:10]{index=10}
    with lookup_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        for row in lookup_rows:
            w.writerow(row)

    # Write index.json with strictly enforced shape :contentReference[oaicite:11]{index=11}
    index = {
        "modes": [
            {
                "name": mode_name,
                "cost": float(cost),
                "events": books_zst.name,     # e.g. "books_base.jsonl.zst"
                "weights": lookup_csv.name,   # e.g. "lookUpTable_base_0.csv"
            }
        ]
    }
    index_json.write_text(json.dumps(index, indent=2), encoding="utf-8")

    # (Optional) delete uncompressed jsonl if you only want the required files
    # books_jsonl.unlink()

    print("✅ Generated 1:1 trial files in:", out_dir.resolve())
    print(" -", index_json.name)
    print(" -", lookup_csv.name)
    print(" -", books_zst.name)

if __name__ == "__main__":
    main()
