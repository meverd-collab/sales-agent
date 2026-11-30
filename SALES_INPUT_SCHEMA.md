# Sales Agent v2 — Input contract

The engine is deterministic and does not call an LLM, CRM, website, customer, or supplier.
It reads a JSON object with five arrays: \`products\`, \`leads\`, \`competitor_quotes\`,
\`deals\`, and \`targets\`.

## Required fields

- products: \`product_id\`, \`currency\`, \`unit\`, \`list_price\`, \`unit_cost\`,
  \`min_margin_pct\`, \`max_discount_pct\`; optional \`our_quality\` (0–1).
- leads: \`lead_id\`, \`product_id\`, \`budget\`, \`units\`, \`need_fit\`,
  \`authority\`, \`timeline_days\`, \`engagement\`; optional \`company\`.
- competitor_quotes: \`product_id\`, \`competitor\`, \`price\`, \`quality\`,
  \`currency\`, \`unit\`, \`observed_at\` (ISO date).
- deals: `rep`, `amount`, `status` (won/lost/open); `closed_at` is required for won/lost and may be empty for open deals.
- targets: \`rep\`, \`monthly_target\`.

## Rules

- Compare competitor quotes only when currency and unit exactly match the product.
- Ignore quotes older than 30 days and future-dated quotes.
- No market price is inferred when there are no valid comparable quotes.
- Never create an offer below the greater of the product margin floor and max-discount floor.
- Never offer more units than the lead budget can afford; zero affordable units means no offer.
- A discount above 10% is marked for human approval. Product margin and max-discount
  limits are hard floors, not approval bypasses.
- A forecast is not estimated until the selected month has at least one won/lost deal.
- Outputs are advisory only. No customer contact, quote dispatch, order, payment, or contract.

No demo CSVs or fabricated business data are included. Keep all monetary fields in one
currency per product and use an explicit comparable unit.
