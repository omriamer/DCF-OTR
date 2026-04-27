"""
Integrates DCF analysis results with Google NotebookLM via the notebooklm-py library.

Requires: pip install notebooklm-py
Authentication: run `notebooklm login` before use, or set NOTEBOOKLM_AUTH_JSON env var.
"""

import asyncio
from datetime import datetime
from decimal import Decimal

from notebooklm import NotebookLMClient
from notebooklm._artifacts import ReportFormat


def format_dcf_as_text(ticker, dcfs, params):
    """
    Format DCF analysis results as structured markdown text for NotebookLM.

    args:
        ticker: stock ticker symbol
        dcfs: dict of {date: {'enterprise_value', 'equity_value', 'share_price', 'date'}}
        params: dict with analysis parameters (discount_rate, earnings_growth_rate, etc.)

    returns:
        markdown-formatted string
    """
    lines = [
        f"# DCF Analysis Report: {ticker}",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## Analysis Parameters",
        f"- Discount Rate (WACC): {float(params.get('discount_rate', 0.1)):.1%}",
        f"- Earnings Growth Rate: {float(params.get('earnings_growth_rate', 0.05)):.1%}",
        f"- CapEx Growth Rate: {float(params.get('cap_ex_growth_rate', 0.045)):.1%}",
        f"- Perpetual Growth Rate: {float(params.get('perpetual_growth_rate', 0.05)):.1%}",
        f"- Forecast Period: {params.get('forecast', 5)} years",
        f"- Interval: {params.get('interval', 'annual')}",
        "",
        "## DCF Valuation Results",
        "",
    ]

    for date, dcf in sorted(dcfs.items()):
        ev = "%.2E" % Decimal(str(dcf["enterprise_value"]))
        eqv = "%.2E" % Decimal(str(dcf["equity_value"]))
        sp = "%.2f" % dcf["share_price"]
        lines += [
            f"### Period ending {date}",
            f"- Enterprise Value: ${ev}",
            f"- Equity Value: ${eqv}",
            f"- Intrinsic Per-Share Value: ${sp}",
            "",
        ]

    lines += [
        "## Methodology",
        "",
        "This report applies a 2-stage Discounted Cash Flow (DCF) model to estimate intrinsic value.",
        "",
        "**Free Cash Flow to Firm (FCFF)**",
        "```",
        "FCFF = EBIT × (1 - Tax Rate) + D&A + ΔNWC + CapEx",
        "```",
        "",
        "**Enterprise Value**",
        "```",
        "EV = NPV(Forecasted FCFs) + NPV(Terminal Value)",
        "Terminal Value = Final FCF × (1 + g) / (WACC - g)   [Gordon Growth Model]",
        "```",
        "",
        "**Equity Value**",
        "```",
        "Equity Value = Enterprise Value - Total Debt + Cash & Equivalents",
        "Intrinsic Share Price = Equity Value / Shares Outstanding",
        "```",
        "",
        "## Data Source",
        "Financial statements sourced from financialmodelingprep.com.",
    ]

    return "\n".join(lines)


class DCFNotebookLM:
    """
    Async context manager that wraps NotebookLMClient for DCF analysis workflows.

    Usage:
        async with DCFNotebookLM() as nlm:
            notebook = await nlm.create_analysis_notebook(ticker, dcfs, params)
            await nlm.generate_briefing(notebook.id)
    """

    def __init__(self, profile=None):
        self.profile = profile
        self._client = None

    async def __aenter__(self):
        self._client = await NotebookLMClient.from_storage(profile=self.profile)
        await self._client.__aenter__()
        return self

    async def __aexit__(self, *args):
        if self._client:
            await self._client.__aexit__(*args)

    async def create_analysis_notebook(self, ticker, dcfs, params):
        """
        Create a NotebookLM notebook and add the DCF results as a text source.

        returns:
            Notebook object
        """
        notebook = await self._client.notebooks.create(f"DCF Analysis: {ticker}")
        text = format_dcf_as_text(ticker, dcfs, params)
        await self._client.sources.add_text(
            notebook.id,
            title=f"{ticker} DCF Report",
            content=text,
            wait=True,
        )
        return notebook

    async def generate_briefing(self, notebook_id):
        """Generate a NotebookLM briefing document from the DCF analysis."""
        return await self._client.artifacts.generate_report(
            notebook_id,
            report_format=ReportFormat.BRIEFING_DOC,
        )

    async def generate_study_guide(self, notebook_id):
        """Generate a study guide covering the DCF analysis."""
        return await self._client.artifacts.generate_study_guide(notebook_id)

    async def generate_audio_overview(self, notebook_id):
        """Generate a podcast-style audio overview of the DCF analysis."""
        return await self._client.artifacts.generate_audio(notebook_id)

    async def ask(self, notebook_id, question):
        """
        Ask NotebookLM a question about the DCF analysis.

        returns:
            answer string with inline citations
        """
        result = await self._client.chat.ask(notebook_id, question)
        return result.answer


async def _async_run(ticker, dcfs, params, action, question):
    async with DCFNotebookLM() as nlm:
        notebook = await nlm.create_analysis_notebook(ticker, dcfs, params)
        print(f"NotebookLM notebook created: '{notebook.title}' (id={notebook.id})")

        if action == "briefing":
            artifact = await nlm.generate_briefing(notebook.id)
            print(f"Briefing document generated (artifact id={artifact.id})")
        elif action == "study_guide":
            artifact = await nlm.generate_study_guide(notebook.id)
            print(f"Study guide generated (artifact id={artifact.id})")
        elif action == "audio":
            artifact = await nlm.generate_audio_overview(notebook.id)
            print(f"Audio overview generated (artifact id={artifact.id})")
        elif action == "ask" and question:
            answer = await nlm.ask(notebook.id, question)
            print(f"\nQ: {question}\nA: {answer}")

        return notebook.id


def run_notebooklm_analysis(ticker, dcfs, params, action="create", question=None):
    """
    Synchronous entry point for NotebookLM integration.

    args:
        ticker: stock ticker
        dcfs: DCF results dict from historical_DCF()
        params: analysis parameters dict
        action: one of 'create', 'briefing', 'study_guide', 'audio', 'ask'
        question: question string (required when action='ask')

    returns:
        NotebookLM notebook id
    """
    return asyncio.run(_async_run(ticker, dcfs, params, action, question))
