# Verify Input

An employee submits a tram fare with an amount and a currency but leaves the receipt reference blank. What should an expense agent do next? Ask for the missing reference. Searching the archive with an empty string would turn a question for the employee into a misleading lookup failure.

This foundation lesson teaches one rule. Before invoking a typed tool, require a nonblank input string. If the check fails, **request missing input**. The original demo records that decision. The extension follows a claim through a local receipt lookup, checks the reply, and explains whether the amount and currency agree. Every example uses invented purchases. No command contacts an expense system, submits a claim, or moves money.

The lesson ID is `tool-contracts-01-required-input` in the `tool-contracts` family. The prerequisite is `route-skill`. Assume the agent has already selected the receipt tool. Your job starts at the point where it could call that tool.

## Contents

- [Quick start](#quick-start)
- [Original demo](#original-demo)
- [Architecture](#architecture)
- [Request and receipt contracts](#request-and-receipt-contracts)
- [Worked examples](#worked-examples)
- [Provenance](#provenance)
- [Failure modes and troubleshooting](#failure-modes-and-troubleshooting)
- [Tests and tradeoffs](#tests-and-tradeoffs)
- [Exercises with solutions](#exercises-with-solutions)

## Quick start

Use Python 3.9 or newer from the project root, where `demo.py` lives. Everything runs offline with the standard library. The `-B` flag keeps Python from writing bytecode caches. Start with a successful batch and then run the full test suite.

```sh
python3 -B -m receipts fixtures/corrected.json
python3 -B -m unittest -v
```

For the learning exercise, open [the mixed inbox](fixtures/inbox.json) and predict how many calls will occur before running it. Count a lookup even if the archive has no matching key. You can check your prediction against the summary in the first worked example. Run that example on its own because it deliberately returns a nonzero exit code.

## Original demo

Read [SKILL.md](SKILL.md) for the short instruction and [policy.json](policy.json) for the machine-readable decision. The policy names the guard `required-input` and labels the condition `input_present`. The actual value comes from the request's `input` member. Sending a separate flag claiming that input is present cannot satisfy the check.

```sh
python3 -B demo.py sample.json
```

The exact output matches [expected.json](expected.json).

```json
[
  {
    "decision": "allow",
    "next": "invoke a typed tool"
  },
  {
    "decision": "block",
    "next": "request missing input"
  },
  {
    "decision": "block",
    "next": "request missing input"
  }
]
```

Follow the three objects in [sample.json](sample.json) in order. The first contains ordinary text. The second contains an empty string. The third omits the member entirely. In [demo.py](demo.py), `eligible` first checks the Python type. Short-circuit evaluation keeps it from calling `strip()` on a number or a missing value. Stripping removes surrounding whitespace, so a string made entirely of tabs and spaces also fails.

The first sample would pass this guard even though “sample input” cannot identify a receipt. That distinction matters when interpreting an allow decision. It answers exactly one question about the request. The extension still has to construct a valid message for the selected tool.

## Architecture

The [original Mermaid source](architecture.mmd) shows the decision alone. This diagram follows the extended batch through the receipt exchange.

```mermaid
flowchart TD
    A[Read requests, policy and archive] --> B{Documents valid?}
    B -->|No| Z[Report file error and stop]
    B -->|Yes| C[Take next row]
    C --> D{Request object?}
    D -->|No| I[Invalid row]
    D -->|Yes| E{Nonblank input string?}
    E -->|No| F[Request missing input]
    E -->|Yes| G{Valid key and claim?}
    G -->|No| I
    G -->|Yes| H[Call archive with Lookup]
    H --> J{Valid corresponding Receipt?}
    J -->|No| K[Record tool error]
    J -->|Yes| L[Compare currency then amount]
    L --> M[Match or review]
    I --> N[Append event]
    F --> N
    K --> N
    M --> N
    N -->|More rows| C
    N -->|Done| O[Print report]
```

[documents.py](receipts/documents.py) reads and fingerprints each file. [tool.py](receipts/tool.py) checks the archive and builds an index once per run. Loading this shared data happens even for a batch of blank requests. Each individual lookup happens only after [agent.py](receipts/agent.py) applies the original `decide` function and validates the claim. The agent checks the supplied policy against the lesson definition so a changed guard cannot silently switch the exercise to another operation.

[contracts.py](receipts/contracts.py) defines the frozen messages. The tool receives a `Lookup` containing just the key. It has no access through that message to the amount the employee hopes to recover. The agent keeps the `Claim` separately and compares it with the returned `Receipt`. [The command entry point](receipts/__main__.py) renders events in their original order.

## Request and receipt contracts

Supply a nonempty JSON array of objects in a UTF-8 file. Here is one complete batch.

```json
[
  {"input": " R-101 ", "currency": "USD", "cents": 1242}
]
```

After the presence check, surrounding whitespace is removed from the key. The remaining characters must be uppercase `R`, a hyphen, and three ASCII digits. Internal spaces fail validation. Keys are identifiers in an in-memory index and never become file paths. Currency must be `USD` or `EUR`. Both use hundredths in this exercise. Enter a whole number of cents from 1 through 100,000,000 inclusive. For example, twelve dollars and forty-two cents becomes `1242`. A quoted number, a decimal like `1242.0`, and the Boolean `true` all fail. Python treats booleans as a subclass of integers, so the contract checks the exact type.

Use only the three fields shown. Extra members can hide spelling mistakes. When input is missing, the agent asks for it first, even if other fields need correction. This ordering gives a predictable first recovery step.

Each entry in [archive.json](fixtures/archive.json) has a unique `key`, a nonblank `merchant`, a `currency`, a nonempty list of positive integer prices called `items`, nonnegative integer `tax`, and a `total` subject to the same money limits as a claim. All monetary fields use cents. For Juniper Stationery, 800 plus 350 gives 1,150 before tax. Adding 92 gives 1,242. The archive verifies that arithmetic independently of any claim.

## Worked examples

### Triage the inbox

```sh
python3 -B -m receipts fixtures/inbox.json
```

Standard output is exactly the following, with exit code 1.

```text
1 matched R-101 | amount and currency agree
2 blocked - | request missing input
3 review R-102 | currency mismatch
4 review R-103 | claim minus receipt +50 cents
5 error R-404 | receipt not found
6 blocked - | request missing input
7 invalid - | expected 1 to 100000000 integer cents
rows=7 calls=4 matched=1
```

Rows two and six need the same follow-up. Ask the submitter to provide the receipt reference. Row seven has a usable reference but supplies a Boolean amount. Those three rows account for the difference between seven requests and four calls. A dash in the key column indicates that the agent never attempted the lookup.

Row three claims 550 US cents for a fare recorded in euro cents. Matching digits alone would produce a false match. The agent stops the comparison at currency and leaves the difference undefined. Row four claims 1,850 US cents against a verified 1,800. The positive sign means the claim exceeds the receipt. Row five reaches the archive with a well-formed key that does not exist.

### Check verified corrections

The [corrected batch](fixtures/corrected.json) contains three independently supported purchases. It demonstrates what a clean submission looks like. The agent never guesses the missing keys or automatically edits the inbox.

```sh
python3 -B -m receipts fixtures/corrected.json
```

Standard output is exactly the following, with exit code 0.

```text
1 matched R-101 | amount and currency agree
2 matched R-102 | amount and currency agree
3 matched R-103 | amount and currency agree
rows=3 calls=3 matched=3
```

### Challenge the evidence

Use the alternate archive to simulate a vendor export that accidentally excludes tax from the total.

```sh
python3 -B -m receipts fixtures/inbox.json --archive fixtures/bad-total.json
```

Standard output is empty. Standard error contains exactly this line, and the command exits with code 2.

```text
error: archive row 1: items plus tax differ from total
```

The archive fails a shared consistency check. No row receives a result based on that archive. Compare [the faulty record](fixtures/bad-total.json) with the first record in the default archive to locate the missing 92 cents.

## Provenance

Run the same inbox with detailed output to inspect the evidence behind each decision.

```sh
python3 -B -m receipts fixtures/inbox.json --json
```

The report includes `events`, `calls`, `matched`, and a `sha256` mapping for the requests, policy, and archive. Each digest covers the exact bytes decoded for that run. Even a formatting change can alter a digest. To reproduce a finding, retain the three original files and the code version alongside the report. Compare the digests first, then use the one-based row number to recover the request.

For object rows, read `decision` and `next` together with `called`. An allowed row can still fail validation before dispatch. A called row includes the normalized key and claim. A validated reply adds the receipt, including the merchant. Comparable amounts include `delta_cents`, calculated as claim minus receipt. The report omits raw rejected input. Hashes help identify changes but cannot establish who supplied a document or whether a purchase occurred.

## Failure modes and troubleshooting

| Symptom | What to check |
| --- | --- |
| `blocked` | Look for an absent, blank, null, or non-string input. Ask for the reference before retrying. |
| `invalid` | Check the row shape, spelling, key format, currency, and integer amount. |
| `error` | Verify the key against the chosen archive. A malformed reply or a reply for another key also fails here. |
| `review` | Compare the original evidence with the submitted amount and currency. Resolve discrepancies with the submitter. |
| Exit 2 | Check file paths, UTF-8 encoding, JSON syntax, duplicate keys, archive totals, and policy contents. |

If Python cannot find `receipts`, change to the directory containing this README and use module execution as shown above. Running the entry file directly bypasses package imports. If a shell script stops after the mixed example, inspect its exit handling. Code 1 means the batch completed with at least one unresolved row. Code 0 requires every row to match. A missing file or malformed document prevents a report entirely.

## Tests and tradeoffs

[The starter test](test_demo.py) covers the original branches. [Agent tests](tests/test_agent.py) wrap a real archive to count calls and inject bad responses. [Archive tests](tests/test_archive.py) check ambiguous keys and malformed prices. [CLI tests](tests/test_cli.py) launch Python subprocesses, capture both output streams, and independently compute source hashes. Run them together with the quick-start test command after each exercise.

The archive fits in memory and is validated in full. This keeps lookups simple but lets one corrupt record stop unrelated claims. Integer cents avoid rounding errors within the two supported currencies. Supporting currencies with different minor units would require changing the data contract. Repeated references are evaluated separately. A match establishes arithmetic agreement only. Duplicate reimbursement detection, employee ownership, and approval would each require additional evidence.

## Exercises with solutions

### 1. Predict a whitespace recovery

Copy the one-row example into a temporary JSON file and replace the key with `"\t\u2003"`. Keep the amount and currency valid. How many calls occur?

**Solution.** JSON decoding produces a tab and an em space. Both disappear under `strip()`. The event is blocked, the recovery is `request missing input`, and the summary is `rows=1 calls=0 matched=0`. Try the string `"0"` next. It passes presence and fails key validation.

### 2. Reverse the difference

Change the cafe claim in a copy of the corrected batch to 1,750 cents. Predict the sign and exit code before running the copy.

**Solution.** Subtracting 1,800 from 1,750 yields −50. Row three reports `claim minus receipt -50 cents`. All three lookups occur, two claims match, and the process exits with code 1. Changing the claim currency to EUR instead removes the numeric difference.

### 3. Test the reply boundary

Imagine a tool returning a valid amount for the wrong purchase. Where should a test introduce the fault?

**Solution.** Set the mock lookup's return value to `Receipt("R-102", "Shop", "USD", 1242)` while requesting `R-101`. Assert that the call occurred, the status is `error`, and the event omits the receipt. The response test in `tests/test_agent.py` demonstrates this technique. Equal amounts cannot compensate for a broken link between request and response.
