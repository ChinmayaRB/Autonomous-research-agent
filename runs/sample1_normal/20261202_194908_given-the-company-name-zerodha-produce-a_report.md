# Agent Report

**Goal:** Given the company name Zerodha, produce a short competitive-landscape brief using public web data.

**Interpretation:** Research Zerodha's market position and identify its main competitors in the Indian brokerage industry to compile a competitive landscape brief.

**Assumptions:**
- The competitive landscape brief should focus on major Indian discount and traditional stockbrokers competing with Zerodha.
- Publicly available financial and market share data as of the current year is sufficient for the brief.

## Summary

Zerodha operates in the Indian brokerage industry facing competition from several major discount and traditional stockbrokers. As of late 2026, Groww leads the market with approximately 30% market share, while Angel One has overtaken Zerodha to become the second-largest broker with nearly 15% market share (~69.99 lakh active clients). Zerodha currently sits in the third position with a market share of about 14.5% (~67.59 lakh active clients). Other notable competitors in this landscape include Upstox, Dhan, 5Paisa, and ICICI Direct.

## Key Findings

- Groww retains the top spot in the Indian stockbroker market with approximately 30% market share. ([source](https://www.thehindubusinessline.com/markets/angel-one-overtakes-zerodha-to-become-indias-second-largest-stockbroker-commands-nearly-15-market-share/article71673604.ece))
- Angel One overtook Zerodha to become India's second-largest stockbroker with nearly 15% market share and 69.99 lakh active clients. ([source](https://www.thehindubusinessline.com/markets/angel-one-overtakes-zerodha-to-become-indias-second-largest-stockbroker-commands-nearly-15-market-share/article71673604.ece))
- Zerodha dropped to the third position with a market share of about 14.5% and 67.59 lakh active clients. ([source](https://www.thehindubusinessline.com/markets/angel-one-overtakes-zerodha-to-become-indias-second-largest-stockbroker-commands-nearly-15-market-share/article71673604.ece))
- Other key competitors in the Indian brokerage industry include Upstox, Dhan, 5Paisa, and ICICI Direct. ([source](https://worldbestshares.com/best-brokers.html))

## What I Did and Why

1. Search the web to identify Zerodha's top competitors in India's stock broking industry, such as Groww, Angel One, and Upstox. — _done, recovered from errors_
2. Fetch a detailed market analysis or comparison page using fetch_page to gather specific metrics on user base, brokerage models, and market share. — _done_
3. Search for recent financial performance or business updates regarding Zerodha and its key rivals to capture current market trends. — _done_
4. Synthesize the gathered information into a structured competitive-landscape brief detailing Zerodha's strengths, market positioning, and key competitors. — _done_

## Failures and Recovery

- Step 1, `web_search`: web_search failed: No results found. → **step recovered**
- Step 1, `fetch_page`: Could not fetch https://www.forbes.com/advisor/in/investing/zerodha-competitors/: 403 Client Error: Forbidden for url: https://www.forbes.com/advisor/in/investing/zerodha-competitors/ → **step recovered**

## Run Statistics

- Model: `gemini-3.5-flash-lite` · Duration: 44.0s
- Tool calls: 6 (2 errors) · Tools used: fetch_page, web_search
- LLM usage: {"calls": 12, "input_tokens": 11811, "output_tokens": 2173}
