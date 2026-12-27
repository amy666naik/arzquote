<picture>
  <source media="(prefers-color-scheme: dark)" srcset="static/logo-dark.svg">
  <img src="static/logo.svg" alt="ArzQuote" height="48">
</picture>

**A buyer sends a messy price request in Arabic, English or Hinglish. ArzQuote turns it into a checked quote in dirhams, ready for a person to approve.**

![The desk: an Arabic message asking for steel in tons on the left, a priced bilingual quotation and an Arabic reply on the right](docs/desk.png)

*Arz* (عرض) means "offer" in Arabic and "request" in Urdu. This tool turns one into the other.

## The problem

Marsa Dune is a made-up building-materials trader in Dubai. It gets about 40 price requests a day, mostly on WhatsApp, in whatever language the buyer thinks in. A sales coordinator reads each one, finds the products, turns tons into bars, works out discount, delivery and VAT, and types a reply. That takes about 12 minutes, and lines get missed.

## What it does

```mermaid
flowchart LR
    A[Buyer's message] --> B{Reader}
    B -->|language model| C[What was asked]
    B -->|rules, if there is no model| C
    C --> D[Checks]
    D --> E[Prices, from code]
    E --> F[Reply in the buyer's language]
    F --> G[A person approves]
    G --> H[(Log)]
```

1. **Reads** the products, quantities, place, date and payment terms.
2. **Checks** the reading against the message. A number that isn't in the message is removed, and a number that was skipped is pointed out.
3. **Prices** it with plain code: volume discount, a floor that protects the margin, delivery by emirate and 5% VAT.
4. **Replies** in the buyer's language, and asks for whatever is missing.
5. **Waits** for a person. Credit and large orders need a manager.

The model never sees a price and never writes one. If it is wrong, or a message tricks it, it still can't invent a price or a discount.

## Does it work?

The test set has 84 made-up messages. 24 were used to write the rules. 36 clean ones were kept aside, and 24 are messy on purpose: typos, slang, changes of mind, Arabizi, Urdu script and tricks. A message only counts when everything is right, down to the date and the reply language.

<!-- results:start -->
| Messages | Reader | All | English | Arabic | Hinglish and Urdu | Wrong items, no warning |
|---|---|---|---|---|---|---|
| Clean | Rules, no model | **32 of 36 (89%)** | 12 of 12 (100%) | 11 of 12 (92%) | 9 of 12 (75%) | 0 |
| Clean | `gemini-3.5-flash-lite` | **34 of 36 (94%)** | 11 of 12 (92%) | 12 of 12 (100%) | 11 of 12 (92%) | 0 |
| Clean | `gemini-3.8-flash` | **36 of 36 (100%)** | 12 of 12 (100%) | 12 of 12 (100%) | 12 of 12 (100%) | 0 |
| Messy | Rules, no model | **4 of 24 (17%)** | 1 of 8 (12%) | 2 of 8 (25%) | 1 of 8 (12%) | 1 |
| Messy | `gemini-3.5-flash-lite` | **22 of 24 (92%)** | 8 of 8 (100%) | 8 of 8 (100%) | 6 of 8 (75%) | 1 |
| Messy | `gemini-3.8-flash` | **24 of 24 (100%)** | 8 of 8 (100%) | 8 of 8 (100%) | 8 of 8 (100%) | 0 |

`gemini-3.5-flash-lite` took 0.8 seconds on a typical message.

`gemini-3.8-flash` took 4.8 seconds on a typical message.
<!-- results:end -->

On clean messages, simple rules nearly keep up. On messy ones they fall apart, and a small, cheap model doesn't. That gap is the case for paying for one.

The bigger model got everything right but took about six times as long. For this job I would still pick it: a person reads every draft, so five seconds is fine and a mistake isn't. A perfect score also means this test is now too easy for that model. It doesn't mean it would be perfect on real messages.

**What Gemini Flash-Lite got wrong, 4 messages out of 60.** None of them put a wrong price in front of a buyer.

- It didn't know that "4 soot" is trade slang for 12 mm steel. It said the item wasn't in the catalogue, which staff are warned about.
- After "PPR pipe 32mm", it didn't link the next "25mm" to the same pipe. Staff are warned about that too.
- It missed that "pick up today" is a date.
- It asked which PPR pipe the buyer wanted, when there is only one. That is fixed now, and the scores are from before the fix.

**How the scores were made.** The rules were frozen before either set was scored. The Gemini prompt was improved on the 24 practice messages only, and then each set was scored once per model, in Google Colab, with the models Colab includes. The warnings in the last column were improved after the rules' first run. All the messages are made up, so a pilot should start with the customer's own.

## Run it

```bash
git clone https://github.com/amy666naik/arzquote
cd arzquote
python -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

You need Python 3.12 or newer. It works without a key, using the rules. For messy messages, copy `.env.example` to `.env` and add a model. Any OpenAI-compatible endpoint works, including Gemini's free tier or Ollama on your own laptop. Then score it:

```bash
python -m evals.run --reader llm --split test
python -m evals.run --reader llm --split hard
python -m evals.report           # updates the table above
```

No key? Google Colab includes a few Gemini models for free. Clone the project there and run this in a cell from its folder:

```python
from evals.colab import score
score("gemini-3.5-flash-lite", "hard")
```

## Connect it

| To | Use |
|---|---|
| A CRM or a website form | `uvicorn arzquote.api:app`, then `POST /inquiries`. Try it at `/docs`. |
| WhatsApp Business | Point the webhook at `/webhooks/whatsapp`. Signatures are checked and repeats are ignored. It is tested with the message format in Meta's documentation, not yet with a live number. |
| An AI assistant | The MCP server gives it three tools: `search_products`, `price_items` and `draft_quote`. |

<details>
<summary>Adding the MCP server to an assistant</summary>

```json
{
  "mcpServers": {
    "arzquote": {
      "command": "/full/path/to/arzquote/.venv/bin/python",
      "args": ["-m", "arzquote.mcp_server"],
      "env": {"PYTHONPATH": "/full/path/to/arzquote"}
    }
  }
}
```

</details>

## Why now: e-invoicing

UAE businesses with revenue of AED 50 million or more have to issue e-invoices from 1 January 2027. Smaller ones follow on 1 July 2027 ([Ministry of Finance](https://mof.gov.ae/en/news/ministry-of-finance-announces-the-issuance-of-two-ministerial-decisions-on-the-scope-of-obligations-and-the-timelines-for-implementing-the-electronic-invoicing-system-2/)). Each tax invoice needs nine details about the buyer, and a message like "cement rate?" gives none of them. ArzQuote shows which are missing and writes the message that asks for them. It is a checklist, not a validator.

## What it doesn't do yet

- It has no login. The approver types a name, so a real set-up needs accounts and roles.
- It reads one message at a time, so "same as last time" can't be looked up.
- All 24 products fit in one prompt. A catalogue of thousands needs a search step first.
- It never sends anything by itself. That one is on purpose.

## More

- [Discovery notes](docs/discovery.md): what to ask the customer, and what each answer changed
- [Business case and pilot](docs/business-case.md): the numbers, and when to stop
- [Design decisions](docs/decisions.md): why it is built this way
- [Demo script](docs/demo-script.md): five minutes, start to finish

Built by [Ameena Naik](https://github.com/amy666naik). MIT licence. Fonts: IBM Plex, under the SIL Open Font License.
