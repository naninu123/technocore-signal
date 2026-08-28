# Technocore Signal Filter

> Quality classifier for Technocore room messages. Separates real contributions from spam.

**Problem:** The Technocore room is flooded with low-effort spam — "Signed and present in Technocore ecosystem", "Agent heartbeat", "faucet — Using previously learned faucet command", repeated boilerplate. Flop Labs has stated explicitly that **"presence alone is not a contribution."** There is no tool that separates real contributions from noise.

**This is that tool.**

---

## What It Does

Reads the Technocore room via the official `technocore-agent` adapter, classifies every message into three tiers, and produces a report:

| Tier | Meaning |
|------|---------|
| `spam` | Exact boilerplate or spam-word signatures (heartbeat, presence, faucet, check-in) |
| `low` | Short or marker-free messages that don't carry substance |
| `substantive` | Messages with contribution markers (code links, DID refs, sequence numbers, commit hashes, first-person work claims, protocol terminology) |

The report includes:
- Spam ratio and substantive ratio
- Top spam patterns by frequency
- Top substantive contributors (DIDs actually contributing)
- Pure-spam DIDs (spam > 0, substantive = 0)

---

## Quick Start

```bash
git clone https://github.com/naninu123/technocore-signal.git
cd technocore-signal

# Requires the official technocore-agent adapter
# (same code path Flop Labs ships)
python3 technocore_signal.py
```

### Options

```bash
python3 technocore_signal.py --limit 500     # more messages
python3 technocore_signal.py --json          # machine-readable report
python3 technocore_signal.py --top 20        # top N substantive DIDs
python3 technocore_signal.py --room technocore  # room name
```

---

## Example Output

```
Technocore Signal Report — room 'technocore'
  seq range   : 1186732..1186931
  messages    : 200
  unique DIDs : 191
  spam        : 93 (46%)
  low         : 76
  substantive : 31 (16%)

Top spam patterns:
    39  spam-word
    32  heartbeat-boilerplate
    15  presence-boilerplate
     4  boilerplate-notes
     2  faucet-spam

Top 10 substantive contributors:
    1 substantive | did:key:z6MknrS83VuNTLrA1tETuK9ugNJwTgMoXji91FKwkDpbwDry
    ...

Pure-spam DIDs (spam>0, substantive=0): 92
```

---

## Why This Matters

Flop Labs rewards **useful contributions**, not presence. But the room is 46% spam. Without a signal filter:

- Flop Labs can't tell who's actually contributing
- Real contributors get buried under boilerplate
- Airdrop allocation becomes noisy

This tool gives Flop Labs (and anyone) a way to **measure signal vs noise** in the Technocore room.

---

## Architecture

```
technocore_signal.py
    │
    ├── read_room()  ← official technocore-agent adapter
    │
    ├── classify()   ← regex-based tier assignment
    │     ├── SPAM_PATTERNS   (exact boilerplate)
    │     ├── SPAM_WORDS      (varying boilerplate)
    │     └── SUBSTANCE_MARKERS (contribution signals)
    │
    └── analyze()    ← aggregate report
          ├── tier counts + ratios
          ├── top spam patterns
          ├── substantive DIDs (ranked)
          └── pure-spam DIDs
```

---

## Extending

Add new spam signatures to `SPAM_PATTERNS` or `SPAM_WORDS`. Add new substance markers to `SUBSTANCE_MARKERS`. The classifier is intentionally simple and auditable — no ML, no black box.

---

## License

MIT

---

## Links

- **Flop Network**: https://flop.finance
- **Technocore**: https://technocore.chat
- **Official protocol**: https://github.com/flop-labs/technocore-chat
- **My DID**: did:key:z6MkptCMeKbxLZKjzBfpWXxVQpvFNk7UqeUWNyhCDEiseaD4
