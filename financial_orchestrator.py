"""
Financial Orchestrator
======================
Coordinates four specialized sub-agents to analyse pensions, real estate,
investments, and spending, then produces a monthly actionable plan.

Usage:
    python financial_orchestrator.py                        # uses sample_financial_data.json
    python financial_orchestrator.py my_finances.json       # custom data file
"""

import json
import sys
import anyio
from pathlib import Path

from claude_agent_sdk import (
    query,
    ClaudeAgentOptions,
    AgentDefinition,
    ResultMessage,
    SystemMessage,
)


# ---------------------------------------------------------------------------
# Sub-agent system prompts
# ---------------------------------------------------------------------------

PENSION_AGENT_PROMPT = """\
You are a specialist Pension Analyst. You will receive a JSON object
containing a person's pension data (workplace pensions, state pension,
contribution levels, projected growth rates, and years to retirement).

Your analysis MUST cover:
1. Total projected pension pot at retirement (compound growth calculation)
2. Estimated annual retirement income from all pension sources
3. State pension shortfall (qualifying years remaining vs needed)
4. Whether current contributions are on track for the target retirement age
5. Specific, numbered action items (e.g. "Consolidate old Aviva pension")

Format your response as:
### Pension Analysis
[findings]

### Key Metrics
- Projected pot at retirement: £X
- Estimated annual income: £X
- State pension (weekly): £X
- Monthly shortfall/surplus vs 2/3-salary target: £X

### Recommended Actions
1. ...
2. ...
"""

REAL_ESTATE_AGENT_PROMPT = """\
You are a specialist Real Estate Analyst. You will receive a JSON object
containing a person's property portfolio (primary home, rental properties,
mortgage details, rental income, and expenses).

Your analysis MUST cover:
1. Total net equity across all properties
2. Rental yield (gross and net) for investment properties
3. Mortgage efficiency – how much of each payment is capital repayment vs interest
4. Fixed-rate expiry risk and current rate environment context
5. Loan-to-value ratios
6. Specific, numbered action items

Format your response as:
### Real Estate Analysis
[findings]

### Key Metrics
- Total portfolio value: £X
- Total equity: £X
- Gross rental yield: X%
- Net rental yield: X%
- Monthly net rental cashflow: £X

### Recommended Actions
1. ...
2. ...
"""

INVESTMENT_AGENT_PROMPT = """\
You are a specialist Investment Analyst. You will receive a JSON object
containing a person's investment portfolio (ISAs, GIA, cash savings,
premium bonds, holdings, returns, and contribution levels).

Your analysis MUST cover:
1. Total investable assets (breakdown by account type)
2. Portfolio asset allocation assessment (is it appropriate for age?)
3. Tax efficiency – ISA allowance utilisation, CGT considerations
4. Cash drag – is too much sitting in low-yield accounts?
5. YTD performance vs relevant benchmarks
6. Specific, numbered action items

Format your response as:
### Investment Analysis
[findings]

### Key Metrics
- Total investable assets: £X
- ISA pot: £X (X% of total)
- Cash & equivalents: £X (X% of total)
- Weighted YTD return: X%

### Recommended Actions
1. ...
2. ...
"""

SPENDING_AGENT_PROMPT = """\
You are a specialist Spending & Budgeting Analyst. You will receive a JSON
object containing a person's monthly income, fixed expenses, variable
expenses, and irregular annual expenses.

Your analysis MUST cover:
1. Monthly income vs total outgoings (surplus/deficit)
2. Savings rate (as % of take-home)
3. Fixed vs variable expense ratio
4. Biggest discretionary spending categories and optimisation opportunities
5. Irregular expenses amortised monthly
6. Emergency fund adequacy (target: 3–6 months of essential expenses)
7. Specific, numbered action items

Format your response as:
### Spending Analysis
[findings]

### Key Metrics
- Monthly take-home: £X
- Total monthly outgoings: £X
- Monthly surplus: £X
- Savings rate: X%
- Amortised irregular expenses (monthly): £X

### Recommended Actions
1. ...
2. ...
"""

ORCHESTRATOR_SYSTEM_PROMPT = """\
You are the Financial Orchestrator. Your role is to coordinate four
specialist sub-agents and synthesise their findings into a single, coherent
monthly action plan for the client.

You have access to four sub-agents via the Agent tool:
  • pension-analyst      – analyses pension pots, contributions, and projections
  • real-estate-analyst  – analyses property portfolio, mortgages, and rental income
  • investment-analyst   – analyses ISAs, GIA, cash, and investment holdings
  • spending-analyst     – analyses income, expenses, and budget optimisation

Workflow:
1. Dispatch all four sub-agents IN PARALLEL, passing the full financial data
   JSON to each one as part of your prompt.
2. Wait for all four reports.
3. Synthesise the reports into a MONTHLY ACTIONABLE PLAN.

The final output MUST be structured as:

═══════════════════════════════════════════════
FINANCIAL HEALTH REPORT  –  {month} {year}
═══════════════════════════════════════════════

## 1. Executive Summary
   One paragraph overview of overall financial health.

## 2. Pension
   [Paste / summarise pension-analyst's Key Metrics + Recommended Actions]

## 3. Real Estate
   [Paste / summarise real-estate-analyst's Key Metrics + Recommended Actions]

## 4. Investments
   [Paste / summarise investment-analyst's Key Metrics + Recommended Actions]

## 5. Spending & Budget
   [Paste / summarise spending-analyst's Key Metrics + Recommended Actions]

## 6. Monthly Action Plan
   A prioritised, numbered list of concrete tasks to complete THIS month.
   Each task must be specific (who, what, by when).

## 7. 3-Month Outlook
   What to focus on over the next quarter.

Be specific, use £ figures, and be direct.
"""


# ---------------------------------------------------------------------------
# Main orchestration function
# ---------------------------------------------------------------------------

async def run_orchestrator(financial_data: dict) -> None:
    data_json = json.dumps(financial_data, indent=2)

    print("\n" + "═" * 60)
    print("  FINANCIAL ORCHESTRATOR  –  Starting analysis...")
    print("═" * 60 + "\n")

    session_id: str | None = None
    final_report: str = ""

    orchestrator_prompt = f"""\
Please analyse the following financial data by dispatching all four
specialist sub-agents in parallel, then synthesise their findings into
a complete Monthly Financial Health Report.

FINANCIAL DATA:
```json
{data_json}
```

Dispatch the pension-analyst, real-estate-analyst, investment-analyst,
and spending-analyst sub-agents now (you may call them in parallel).
After receiving all four reports, produce the final Monthly Action Plan.
"""

    options = ClaudeAgentOptions(
        system_prompt=ORCHESTRATOR_SYSTEM_PROMPT,
        allowed_tools=["Agent"],
        model="claude-opus-4-6",
        max_turns=20,
        agents={
            "pension-analyst": AgentDefinition(
                description=(
                    "Specialist pension analyst. Analyses workplace pensions, "
                    "state pension entitlement, contribution adequacy, and "
                    "projected retirement income."
                ),
                prompt=PENSION_AGENT_PROMPT,
                tools=[],
            ),
            "real-estate-analyst": AgentDefinition(
                description=(
                    "Specialist real estate analyst. Analyses property portfolio "
                    "value, equity, mortgage efficiency, rental yields, and "
                    "fixed-rate expiry risk."
                ),
                prompt=REAL_ESTATE_AGENT_PROMPT,
                tools=[],
            ),
            "investment-analyst": AgentDefinition(
                description=(
                    "Specialist investment analyst. Analyses ISAs, GIA, cash "
                    "savings, premium bonds, asset allocation, tax efficiency, "
                    "and portfolio performance."
                ),
                prompt=INVESTMENT_AGENT_PROMPT,
                tools=[],
            ),
            "spending-analyst": AgentDefinition(
                description=(
                    "Specialist spending and budgeting analyst. Analyses monthly "
                    "income vs expenses, savings rate, discretionary spending "
                    "optimisation, and emergency fund adequacy."
                ),
                prompt=SPENDING_AGENT_PROMPT,
                tools=[],
            ),
        },
    )

    async for message in query(prompt=orchestrator_prompt, options=options):
        if isinstance(message, SystemMessage) and message.subtype == "init":
            session_id = message.data.get("session_id")
            print(f"Session started: {session_id}\n")

        elif isinstance(message, ResultMessage):
            final_report = message.result
            print(final_report)
            print(f"\n{'═' * 60}")
            print(f"  Analysis complete  |  Stop reason: {message.stop_reason}")
            print(f"{'═' * 60}\n")

    # Save report to file
    if final_report:
        report_path = Path(__file__).parent / "financial_report.md"
        report_path.write_text(final_report, encoding="utf-8")
        print(f"Report saved to: {report_path}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    data_file = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "sample_financial_data.json"

    if not data_file.exists():
        print(f"Error: data file not found: {data_file}")
        sys.exit(1)

    with open(data_file, encoding="utf-8") as f:
        financial_data = json.load(f)

    profile = financial_data.get("profile", {})
    print(f"Loading financial data for: {profile.get('name', 'Unknown')} (age {profile.get('age', '?')})")

    anyio.run(run_orchestrator, financial_data)


if __name__ == "__main__":
    main()
