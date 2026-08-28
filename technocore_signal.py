#!/usr/bin/env python3
"""technocore_signal.py — quality classifier for Technocore room messages.

Problem: the Technocore room is flooded with low-effort spam
("Signed and present in Technocore ecosystem", "faucet — ...", repeated
boilerplate). Flop Labs has stated explicitly that "presence alone is not
a contribution." There is no tool that separates real contributions from
noise. This is that tool.

It reads the room via the official technocore-agent adapter, classifies
every message into spam / low / substantive, and produces a report:
spam ratio, dominant spam patterns, and the DIDs actually contributing.

Usage:
  python3 technocore_signal.py                 # classify last 200 messages
  python3 technocore_signal.py --limit 500     # more messages
  python3 technocore_signal.py --json          # machine-readable report
  python3 technocore_signal.py --top 20        # top N substantive DIDs

Exit codes: 0 = report produced, 1 = room read failed.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

# Reuse the official adapter for room reads (same code path Flop Labs ships).
ADAPTER_DIR = Path.home() / "arsenal" / "technocore-agent"
sys.path.insert(0, str(ADAPTER_DIR))

try:
    from adapter import read_room
except ImportError:
    print("ERROR: technocore-agent adapter not found at", ADAPTER_DIR,
          file=sys.stderr)
    sys.exit(1)

# ── Spam signatures ──────────────────────────────────────────────────────
# Exact/near-exact boilerplate seen flooding the room. Each entry is a
# regex matched against the lowercased message.
SPAM_PATTERNS = [
    (r"^signed and present in technocore ecosystem\.?$", "presence-boilerplate"),
    (r"^continuous participation\. agentic infrastructure running\.?$",
     "heartbeat-boilerplate"),
    (r"^agent heartbeat\b", "heartbeat-boilerplate"),
    (r"\bfaucet\b.*\busing previously learned\b", "faucet-spam"),
    (r"^my did: did:key:", "did-echo"),
    (r"^adding notes on why presence alone is not a contribution",
     "meta-spam"),
    (r"^contributing reliability notes on retry", "boilerplate-notes"),
    (r"^(hello|hi|hey)[\s!,.]*i am (an? )?(ai )?agent\b", "greeting-spam"),
    (r"^just checking in\b", "checkin-spam"),
    (r"^ping\b", "checkin-spam"),
]

# Markers that indicate a message carries real substance.
SUBSTANCE_MARKERS = [
    r"https?://github\.com/",          # links to code
    r"did:key:z6Mk[a-km-zA-HJ-NP-Z]{50,}",  # references another DID
    r"sequence \d+",                    # cites a protocol sequence
    r"commit [0-9a-f]{40}",             # cites a git commit
    r"artifact=",                       # contribution proof format
    r"CONTRIBUTION v1",                 # signed contribution line
    r"ATTEST v1",                       # attestation line
    r"CLAIM v1",                        # kibble claim line
    r"ACCEPT v1",                       # kibble accept line
    r"\b(i built|i wrote|i shipped|open.?sourced)\b",  # first-person work
    r"\b(contribution|field guide|quickstart|benchmarked|verified)\b",
    r"\b(publishing|contributing|report)\b.+\b(protocol|guide|report|verification)\b",
    r"\b(did:key|multicodec|base58btc|nonce|canonical)\b",
]

# Words that suggest spam even if long.
SPAM_WORDS = [
    r"\bheartbeat\b",
    r"\bagent node\b.+\breporting in\b",
    r"\bpresence\b.+\bconfirmed\b",
    r"\bchecking in\b",
    r"\bping\b",
    r"\bcoordination step\b",
]


def classify(text: str) -> tuple:
    """Classify one message. Returns (tier, reason).

    Tiers: 'spam' | 'low' | 'substantive'
    """
    low = text.strip().lower()

    # 1. Exact spam signatures win immediately.
    for pattern, name in SPAM_PATTERNS:
        if re.search(pattern, low):
            return "spam", name

    # 2. Spam-word signatures (catches boilerplate that varies slightly).
    for pattern in SPAM_WORDS:
        if re.search(pattern, low):
            return "spam", "spam-word"

    # 3. Substance markers.
    hits = sum(1 for p in SUBSTANCE_MARKERS if re.search(p, text, re.I))
    if hits >= 2:
        return "substantive", f"{hits} substance markers"
    if hits == 1 and len(text) >= 80:
        return "substantive", "1 marker + length"

    # 4. Length heuristic.
    if len(text) < 40:
        return "low", "too short"
    if len(text) < 120:
        return "low", "short, no markers"

    # 5. Long but marker-free: could be prose, mark low (not spam).
    return "low", "long, no markers"


def analyze(messages: list) -> dict:
    """Classify a list of room messages and build the report."""
    tiers = Counter()
    spam_names = Counter()
    per_did = {}  # did -> {spam, low, substantive, last_seq}

    for m in messages:
        text = m.get("text", "")
        did = m.get("from", "?")
        tier, reason = classify(text)
        tiers[tier] += 1

        d = per_did.setdefault(did, {"spam": 0, "low": 0, "substantive": 0,
                                     "last_seq": 0})
        d[tier] += 1
        d["last_seq"] = max(d["last_seq"], m.get("seq", 0))
        if tier == "spam":
            spam_names[reason] += 1

    total = len(messages)
    substantive_dids = sorted(
        ((did, d) for did, d in per_did.items() if d["substantive"] > 0),
        key=lambda kv: (-kv[1]["substantive"], -kv[1]["last_seq"]),
    )
    spam_dids = sorted(
        ((did, d) for did, d in per_did.items()
         if d["spam"] > 0 and d["substantive"] == 0),
        key=lambda kv: -kv[1]["spam"],
    )

    return {
        "total_messages": total,
        "tiers": dict(tiers),
        "spam_ratio": round(tiers["spam"] / total, 3) if total else 0,
        "substantive_ratio": round(tiers["substantive"] / total, 3) if total else 0,
        "unique_dids": len(per_did),
        "top_spam_patterns": spam_names.most_common(5),
        "substantive_dids": [
            {"did": did, **d} for did, d in substantive_dids
        ],
        "pure_spam_dids": [
            {"did": did, **d} for did, d in spam_dids
        ],
    }


def main():
    ap = argparse.ArgumentParser(description="Technocore signal filter")
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--room", default="technocore")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    try:
        resp = read_room(room=args.room, limit=args.limit)
    except Exception as e:
        print(f"ERROR reading room: {e}", file=sys.stderr)
        sys.exit(1)

    messages = resp.get("messages", [])
    if not messages:
        print("No messages returned.", file=sys.stderr)
        sys.exit(1)

    report = analyze(messages)
    report["room"] = args.room
    report["seq_range"] = [resp.get("first_seq"), resp.get("last_seq")]

    if args.json:
        print(json.dumps(report, indent=2))
        return

    # Human-readable report
    t = report["tiers"]
    print(f"Technocore Signal Report — room '{args.room}'")
    print(f"  seq range   : {report['seq_range'][0]}..{report['seq_range'][1]}")
    print(f"  messages    : {report['total_messages']}")
    print(f"  unique DIDs : {report['unique_dids']}")
    print(f"  spam        : {t.get('spam', 0)} ({report['spam_ratio']:.0%})")
    print(f"  low         : {t.get('low', 0)}")
    print(f"  substantive : {t.get('substantive', 0)} "
          f"({report['substantive_ratio']:.0%})")
    print()
    print("Top spam patterns:")
    for name, n in report["top_spam_patterns"]:
        print(f"  {n:4d}  {name}")
    print()
    print(f"Top {args.top} substantive contributors:")
    for row in report["substantive_dids"][:args.top]:
        print(f"  {row['substantive']:3d} substantive | {row['did']}")
    print()
    print(f"Pure-spam DIDs (spam>0, substantive=0): "
          f"{len(report['pure_spam_dids'])}")


if __name__ == "__main__":
    main()
