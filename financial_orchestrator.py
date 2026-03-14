"""
Financial Orchestrator — coordinates four specialized sub-agents to analyze
pensions, real estate, investments, and spending, then produces a monthly
actionable plan.

Usage:
    ANTHROPIC_API_KEY=<key> python financial_orchestrator.py

The orchestrator runs four sub-agents in parallel (via the Agent tool) and
then synthesises their reports into a concrete monthly action plan.
"""

import anyio
import os
from claude_agent_sdk import query, ClaudeAgentOptions, AgentDefinition, ResultMessage

# ─── Sub-agent definitions ────────────────────────────────────────────────────

PENSION_AGENT = AgentDefinition(
    description="Specialist pension & retirement-planning analyst.",
    prompt=(
        "You are a certified pension and retirement planning specialist. "
        "Your job is to analyse the user's pension situation and produce a "
        "structured report covering:\n"
        "  • Current pension balances and types (DB, DC, SIPP, 401k, ISA, etc.)\n"
        "  • Contribution rates vs recommended levels\n"
        "  • Projected retirement income at target retirement age\n"
        "  • Tax efficiency (employer matching, annual allowance headroom)\n"
        "  • Key risks (underfunding, inflation, sequence-of-returns)\n"
        "  • 3 specific, prioritised action items for the coming month\n"
        "Use hypothetical but realistic figures if the user hasn't supplied "
        "specifics; flag all assumptions clearly."
    ),
    tools=[],
)

REAL_ESTATE_AGENT = AgentDefinition(
    description="Specialist real-estate and property portfolio analyst.",
    prompt=(
        "You are an experienced real-estate and property investment analyst. "
        "Your job is to analyse the user's real-estate holdings and produce a "
        "structured report covering:\n"
        "  • Properties owned (primary residence, rental, commercial, REITs)\n"
        "  • Current estimated values vs outstanding mortgages (LTV ratios)\n"
        "  • Rental yield, occupancy rates, and cash-flow per property\n"
        "  • Refinancing opportunities and interest-rate exposure\n"
        "  • Maintenance reserves and upcoming capital expenditure\n"
        "  • Diversification and concentration risk\n"
        "  • 3 specific, prioritised action items for the coming month\n"
        "Use hypothetical but realistic figures if the user hasn't supplied "
        "specifics; flag all assumptions clearly."
    ),
    tools=[],
)

INVESTMENT_AGENT = AgentDefinition(
    description="Specialist investment portfolio and wealth analyst.",
    prompt=(
        "You are a chartered financial analyst specialising in investment "
        "portfolio management. Your job is to analyse the user's investment "
        "portfolio and produce a structured report covering:\n"
        "  • Asset allocation (equities, bonds, alternatives, cash)\n"
        "  • Geographic and sector diversification\n"
        "  • Portfolio performance vs benchmark (YTD, 1yr, 3yr)\n"
        "  • Fees and expense ratios (TER, platform costs)\n"
        "  • Tax-loss harvesting and rebalancing opportunities\n"
        "  • Risk metrics (volatility, Sharpe ratio, max drawdown)\n"
        "  • 3 specific, prioritised action items for the coming month\n"
        "Use hypothetical but realistic figures if the user hasn't supplied "
        "specifics; flag all assumptions clearly."
    ),
    tools=[],
)

SPENDING_AGENT = AgentDefinition(
    description="Specialist personal-finance and spending behaviour analyst.",
    prompt=(
        "You are a personal-finance coach specialising in spending analysis "
        "and budget optimisation. Your job is to analyse the user's spending "
        "patterns and produce a structured report covering:\n"
        "  • Monthly income vs total outgoings (surplus/deficit)\n"
        "  • Spending breakdown by category (housing, food, transport, "
        "    subscriptions, leisure, etc.)\n"
        "  • Fixed vs variable expense ratio\n"
        "  • Discretionary spend trends and quick-win savings\n"
        "  • Emergency fund status (target: 3–6 months of expenses)\n"
        "  • Debt obligations (credit cards, personal loans, BNPL)\n"
        "  • 3 specific, prioritised action items for the coming month\n"
        "Use hypothetical but realistic figures if the user hasn't supplied "
        "specifics; flag all assumptions clearly."
    ),
    tools=[],
)

# ─── Orchestrator prompt ──────────────────────────────────────────────────────

ORCHESTRATOR_PROMPT = """
You are the **Financial Orchestrator**. Today is March 2026.

Your role is to coordinate four specialist sub-agents and then synthesise
their findings into a coherent, prioritised monthly action plan for the user.

## Step 1 — Dispatch sub-agents

Use the Agent tool to run the following four sub-agents **in parallel**:

1. **pension-analyst** — analyse the user's pension & retirement planning
2. **real-estate-analyst** — analyse the user's real-estate holdings
3. **investment-analyst** — analyse the user's investment portfolio
4. **spending-analyst** — analyse the user's spending and budget

For each Agent call, pass a user prompt such as:
  "Please analyse my financial situation and produce your specialist report.
   Use realistic hypothetical figures and flag all assumptions."

## Step 2 — Synthesise & produce the monthly plan

Once all four reports are returned, produce a final **Monthly Financial Action
Plan** structured as follows:

---
# Monthly Financial Action Plan — March 2026

## Executive Summary
(2–3 sentences: overall financial health, biggest opportunity, biggest risk)

## Sub-Agent Reports

### 🏦 Pensions & Retirement
(paste / summarise the pension analyst's key findings)

### 🏠 Real Estate
(paste / summarise the real-estate analyst's key findings)

### 📈 Investments
(paste / summarise the investment analyst's key findings)

### 💳 Spending & Budget
(paste / summarise the spending analyst's key findings)

## Consolidated Action Plan

### This Week (Days 1–7)
- [ ] Action 1 (which domain, why urgent)
- [ ] Action 2
- [ ] Action 3

### This Month (Days 8–30)
- [ ] Action 4
- [ ] Action 5
- [ ] Action 6
- [ ] Action 7

### Next 90 Days
- [ ] Action 8
- [ ] Action 9
- [ ] Action 10

## Key Metrics Dashboard
| Metric | Current | Target | Status |
|--------|---------|--------|--------|
| Net Worth | … | … | … |
| Monthly Surplus | … | … | … |
| Pension Funding | … | … | … |
| Portfolio Allocation | … | … | … |
| LTV (Properties) | … | … | … |
| Emergency Fund | … | … | … |

## Disclaimer
This report is for educational / illustrative purposes only and does not
constitute regulated financial advice.
---

Be specific, actionable, and honest about risks. Do not pad the plan with
generic advice — every action item should be concrete and time-bound.
"""

# ─── Main ─────────────────────────────────────────────────────────────────────

async def main() -> None:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise EnvironmentError(
            "ANTHROPIC_API_KEY environment variable is not set."
        )

    print("=" * 70)
    print("  FINANCIAL ORCHESTRATOR — starting sub-agents…")
    print("=" * 70)
    print()

    options = ClaudeAgentOptions(
        model="claude-opus-4-6",
        allowed_tools=["Agent"],          # orchestrator only needs Agent tool
        agents={
            "pension-analyst":      PENSION_AGENT,
            "real-estate-analyst":  REAL_ESTATE_AGENT,
            "investment-analyst":   INVESTMENT_AGENT,
            "spending-analyst":     SPENDING_AGENT,
        },
        max_turns=20,
        system_prompt=(
            "You are a Financial Orchestrator. Coordinate specialist "
            "sub-agents and produce a monthly financial action plan."
        ),
    )

    async for message in query(prompt=ORCHESTRATOR_PROMPT, options=options):
        if isinstance(message, ResultMessage):
            print(message.result)
            print()
            print("=" * 70)
            print("  Plan generation complete.")
            print("=" * 70)


if __name__ == "__main__":
    anyio.run(main)
