# Workflow — Tender Comparison (plain-language SOP)

> These are the steps a person who knows how to read tenders normally takes, written for an AI agent to follow. This is not code.
> The practitioner writes this. The agent follows it. The tools do the arithmetic.

## Trigger
Two or more quotations / tenders have been received for the same works or the same purchase, and someone must decide which to take forward.

## Inputs
- One PDF per tender (all in one folder)
- A scope benchmark file, `config/scope_benchmarks.json`: the items this job must include, and a reference price for each (usually taken from the most complete tender)

## Steps

1. **Read each tender, including the small-print notes.** Do not look only at the total price page. For each, extract: company, total price, line items, duration, payment terms, deposit, warranty, validity, and every "excluded / quoted separately / charged at cost / provisional sum".
   → Tool: `extract_tenders.py`

2. **Build a common comparison basis.** Where a tender leaves out a required item, add it back at the benchmark price and state that it is an estimate and where the benchmark comes from.
   → Tool: `compare_tenders.py`

3. **Flag the risk clauses.** High deposit, short warranty, short validity, price adjustment clause, provisional sum, conditional programme: list each one. Do not just write "there are risks".
   → Tool: `compare_tenders.py`

4. **Write a recommendation of 150 words at most.** How the tenders compare on the same basis (name no winner), which carries the most risk (cite the tender and note numbers), and two or three points to clarify with bidders before deciding.
   → The agent writes it (a person reviews it)

5. **Stop.** Hand over to the decision-maker. No bidder is contacted automatically.

## Human gate
- The decision-maker confirms whether the add-back estimates are reasonable
- If needed, clarifications are sent to bidders (by a person, not the agent)
- The award decision and the signature: a person

## Outputs
`outputs/tenders_extracted.json` · `outputs/tender_comparison.md` · `outputs/tender_recommendation.md` (all DRAFT)

## Common mistakes this SOP prevents
- Signing as soon as one price looks "cheapest": after the excluded items are added back the prices may be about the same, with more risk
- Missing a material price adjustment clause buried in note 8
- Letting AI "guess" market prices: this SOP allows only benchmark prices with a stated source
