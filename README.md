<picture>
  <source media="(prefers-color-scheme: dark)" srcset="static/logo-dark.svg">
  <img src="static/logo.svg" alt="ArzQuote" height="48">
</picture>

**An AI assistant that turns messy customer messages in three languages into checked quotes.**

**[Try it in your browser](https://amy666naik.github.io/arzquote/)**. There is nothing to install, and what you type stays on your computer. The demo reads with the plain rules, not an AI model, so give it the clean messages.

A customer writes "bhai do sau piece gypsum board aur pachaas hara wala, 30 din credit" or its Arabic or English version. ArzQuote works out what they want, prices it from the company's own price list, and drafts a reply in their language. A person checks it and approves it.

[![A Hinglish message is typed in, the quotation appears with GST worked out, a manager approves it, and the reply is ready in Hinglish](docs/demo.gif)](https://amy666naik.github.io/arzquote/)

*Arz* (عرض) means "offer" in Arabic and "request" in Urdu. This tool turns one into the other.

## Who it's for

Any company that gets price requests as messages and answers them by hand from a price list. Two made-up ones are included:

| | Building materials, Dubai | IT supplies, Bengaluru |
|---|---|---|
| Money and tax | AED, 5% VAT | ₹ with Indian commas, 18% GST |
| Delivery | By emirate | By city |
| Customers write in | English, Arabic, Hinglish and Urdu | English, Hinglish and Urdu |
| The awkward part | Tons have to become bars, square metres have to become boards | 12A is a toner, 12 is a quantity |

The second one was added with **three data files and no change to the code**: the company's settings, its products and its delivery areas. See [Adding a company](#adding-a-company).

The film above is the Bengaluru company. This is the Dubai one, with an Arabic message that asks for steel in tons:

![The desk for the Dubai company: an Arabic message asking for steel in tons on the left, a priced quotation and an Arabic reply on the right](docs/desk.png)

## What it does

```mermaid
flowchart LR
    A[Customer's message] --> B{Reader}
    B -->|language model| C[What was asked]
    B -->|rules, if there is no model| C
    C --> D[Checks]
    D --> E[Prices, from code]
    E --> F[Reply in their language]
    F --> G[A person approves]
    G --> H[(Log)]
```

1. **Reads** the products, quantities, place, date and payment terms.
2. **Checks** the reading against the message. A number that isn't in the message is removed, and a number that was skipped is pointed out.
3. **Prices** it with plain code: volume discount, a floor that protects the margin, delivery and tax.
4. **Replies** in the customer's language, and asks for whatever is missing.
5. **Waits** for a person. Credit and large orders need a manager.

The model never sees a price and never writes one. If it is wrong, or a message tricks it, it still can't invent a price or a discount.

## Does it work?

There are 108 made-up messages with known answers. 24 were used to build the tool. The other 84 were kept aside, and 36 of those are messy on purpose: typos, slang, changes of mind, mixed languages, Urdu script and tricks. The table counts messages where **everything** was right, down to the date and the reply language.

<!-- results:start -->
| Company | Messages | Rules, no AI | Gemini 3.5 Flash-Lite | Gemini 3.8 Flash |
| --- | --- | --- | --- | --- |
| Building materials, Dubai | 36 clean | 32 | 34 | 36 |
|  | 24 messy | 4 | 22 | 24 |
| IT supplies, Bengaluru | 12 clean | 11 | 10 | 12 |
|  | 12 messy | 1 | 8 | 12 |
| **All** |  | **48 of 84 (57%)** | **74 of 84 (88%)** | **84 of 84 (100%)** |

| Language | Rules, no AI | Gemini 3.5 Flash-Lite | Gemini 3.8 Flash |
| --- | --- | --- | --- |
| English | 20 of 32 (62%) | 30 of 32 (94%) | 32 of 32 (100%) |
| Arabic | 13 of 20 (65%) | 20 of 20 (100%) | 20 of 20 (100%) |
| Hinglish and Urdu | 15 of 32 (47%) | 24 of 32 (75%) | 32 of 32 (100%) |

Wrong product or quantity with no warning to staff: Rules, no AI 2, Gemini 3.5 Flash-Lite 2, Gemini 3.8 Flash 0.

Typical time for one message: Gemini 3.5 Flash-Lite 0.8 seconds, Gemini 3.8 Flash 5.2 seconds.
<!-- results:end -->

On clean messages, simple rules nearly keep up. On messy ones they fall apart, and a language model doesn't. That gap is the case for paying for one.

**The second company is the harder test, because nothing was tuned for it.** The small model slipped there, from 56 of 60 right in Dubai to 18 of 24 in Bengaluru. The bigger one got everything right, but takes about five seconds a message instead of one. For this job I would pick the bigger one: a person reads every draft, so five seconds is fine and a mistake isn't.

A perfect score also means this test is now too easy for that model. It doesn't mean it would be perfect on real messages.

**What Gemini Flash-Lite got wrong, 10 messages out of 84.** None of them put a wrong price in front of a customer. The ones worth knowing:

- It read "change my earlier order from 10 keyboards to 25" as small talk, so that request would have been missed.
- It answered an Urdu message in Arabic, because the two share a script.
- It didn't know that "4 soot" is trade slang for 12 mm steel. It said the item wasn't in the catalogue instead of guessing.
- It asked which mouse, when the customer had already said "same type" as the wireless keyboards.

All 10 are on the app's Accuracy page.

**How the scores were made.** The rules were frozen before anything was scored. The Gemini prompt was improved on 24 practice messages for Dubai and nothing else. Each set was then scored once per model, in Google Colab, with the models Colab includes. One small bug that the Dubai set showed was fixed afterwards, and the Dubai scores are from before the fix. The warnings to staff were also improved after the rules' first run. All the messages are made up, so a pilot should start with the company's own.

## Run it

You need Python 3.12 or newer. It works without a key, using the rules.

```bash
git clone https://github.com/amy666naik/arzquote
cd arzquote
python -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

For messy messages, copy `.env.example` to `.env` and add a model. Any OpenAI-compatible endpoint works, including Gemini's free tier or Ollama on your own laptop. Then score it:

```bash
python -m evals.run --reader llm --split hard
python -m evals.run --reader llm --split hard --business bengaluru-it
python -m evals.report           # updates the tables above
```

No key? Google Colab includes a few Gemini models for free. Clone the project there and run this in a cell from its folder:

```python
from evals.colab import score
score("gemini-3.5-flash-lite", "hard", "bengaluru-it")
```

## Adding a company

Make a folder in `data/` with three files, using one of the two examples as a pattern:

| File | What goes in it |
|---|---|
| `business.json` | Name, currency, tax, discounts, delivery fees, and what needs a manager |
| `catalog.json` | Products, prices, costs, stock, and what its customers call each one |
| `places.json` | Delivery areas and the neighbourhoods inside them |

It then shows up in the app. Add a `golden.jsonl` with some real messages from its customers and the right answers, and `python -m evals.run --business your-folder` tells you how well it reads them before anyone relies on it.

## Connect it

| To | Use |
|---|---|
| A CRM or a website form | `uvicorn arzquote.api:app`, then `POST /inquiries`. Try it at `/docs`. |
| WhatsApp Business | Point the webhook at `/webhooks/whatsapp`. Signatures are checked and repeats are ignored. It is tested with the message format in Meta's documentation, not yet with a live number. |
| An AI assistant | The MCP server gives it three tools: `search_products`, `price_items` and `draft_quote`. All three only read, and are labelled that way. |

The API takes a `business` with each message. WhatsApp and MCP serve one business at a time, set with `BUSINESS=bengaluru-it`.

<details>
<summary>Adding the MCP server to an assistant</summary>

```json
{
  "mcpServers": {
    "arzquote": {
      "command": "/full/path/to/arzquote/.venv/bin/python",
      "args": ["-m", "arzquote.mcp_server"],
      "env": {"PYTHONPATH": "/full/path/to/arzquote", "BUSINESS": "dubai-building"}
    }
  }
}
```

</details>

## Local rules, when a company needs them

UAE companies with revenue of AED 50 million or more have to issue e-invoices from 1 January 2027, and smaller ones from 1 July 2027 ([Ministry of Finance](https://mof.gov.ae/en/news/ministry-of-finance-announces-the-issuance-of-two-ministerial-decisions-on-the-scope-of-obligations-and-the-timelines-for-implementing-the-electronic-invoicing-system-2/)). Each tax invoice needs nine details about the buyer, and a message like "cement rate?" gives none of them. For the Dubai trader, ArzQuote shows which are missing and writes the message that asks for them. It is a checklist, not a validator, and it is switched on in that company's settings.

## What it doesn't do yet

- It has no login. The approver types a name, so a real set-up needs accounts and roles.
- It reads one message at a time, so "same as last time" can't be looked up.
- About 24 products fit in one prompt. A catalogue of thousands needs a search step first.
- It uses one tax rate for each company. A shop that sells goods at different GST rates would need a rate for each product.
- It never sends anything by itself. That one is on purpose.

## Help make it better

- **Break the demo.** Type the way people really write. If it reads something wrong, [tell me](https://github.com/amy666naik/arzquote/issues/new?template=misread.yml). Those messages are the most useful thing you can send, and you don't need to write any code.
- **Pick a task.** The [open issues](https://github.com/amy666naik/arzquote/issues) say what is wanted and which files to look in.
- **First pull request?** [CONTRIBUTING.md](CONTRIBUTING.md) starts from zero.

## More

- [Design decisions](docs/decisions.md): why it is built this way
- [Demo script](docs/demo-script.md): five minutes, start to finish
- One company worked through in full, the Dubai trader: [discovery notes](docs/discovery.md) and [business case and pilot](docs/business-case.md)

Built by [Ameena Naik](https://github.com/amy666naik). If you work on something like this, [say hello](https://www.linkedin.com/in/ameena-naik-a72580287). MIT licence. Fonts: IBM Plex, under the SIL Open Font License.
