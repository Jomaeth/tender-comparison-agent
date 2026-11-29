# Workflow — Tender Comparison (plain-language SOP)

> These are the steps a person who can read tenders normally takes, written for an AI agent to follow. It is not code.
> The practitioner writes this. The agent follows it. The tools do the arithmetic.

## Trigger
Two or more quotations / tenders for the same job or the same procurement arrive and need to be compared on one basis before anything is signed.

## Inputs
- One PDF per tender (in one folder)
- A scope benchmark file (for example `config/scope_benchmarks.json`): required items, base units, tender reference quantities, reference prices with low and high values, conversion factors, risk thresholds

## Steps

1. **Read every tender, including the small-print notes.** From each, take: company, total, line items (unit, quantity, unit rate, amount), programme, payment, deposit, warranty, validity, and every exclusion ("不包括" not included / "另行報價" quoted separately / "實報實銷" charged at cost / "暫定數" provisional sum). If something cannot be read clearly, stop; do not guess.
   → Tool: `extract_tenders.py`
2. **Check the arithmetic.** Does quantity × unit rate equal the amount? Do the line items add up to the tender total? List both figures only; do not change them yourself.
3. **Put them on the same comparison basis.** Convert units; mark any quantity that differs from the tender reference. Where a missing item has a benchmark price, add it back and state "estimate · benchmark source"; where it has none, mark it "incomplete" and do not treat it as 0. Where the gap is no larger than the range of the estimates, state that the totals cannot be placed in order on this basis.
4. **Flag risk clauses.** High deposit, short warranty, short validity, material price adjustment, provisional sums, conditional programme — cite the note or clause for each. Watch for negations ("不設物價調整", no price adjustment, is not a risk).
   → Tool for steps 2–4: `compare_tenders.py`
5. **Write a findings note of no more than 150 words.** What differs, what the risks are, and two or three points to clarify before deciding. **Do not write which tender is better, which is better value, or which one to use.**
   → The agent writes; `check_recommendation.py` checks
6. **Stop.** Hand over to the director. No bidder is contacted automatically.

## Human gate
- The director (and the reviewer) checks the list: arithmetic differences, estimated fill-backs, risk clauses, incomplete items, quantity differences
- Where needed, clarifications are sent to bidders (by a person, not the agent)
- Supplier selected, approved sum, signature and date: filled in by the director personally

## Outputs
`tenders_extracted.json` · `tender_comparison.md` · `comparison.json` · `tender_recommendation.md` · `tender_comparison_report.pdf` (all DRAFT, written in `outputs/`)

## Common mistakes this SOP prevents
- Signing as soon as one looks "cheapest" — after adding back what is not included, the totals may no longer be separable
- Treating a missing item as 0
- Comparing unit rates across different units
- Not re-checking multiplications and totals
- Not reading the price-adjustment clause in the notes
- Using AI to "estimate" market prices — only benchmark prices with a stated source may be used
