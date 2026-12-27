# Demo script: five minutes

Open the app on the Desk page. Pick each example from the list.

**1. The problem (30 seconds).** "A building-materials trader in Dubai gets about 40 price requests a day on WhatsApp, in three languages. Each one takes about 12 minutes to answer, and lines get missed."

**2. Arabic: rebar in tons for Mussafah (75 seconds).** "The buyer writes in Arabic and asks in tons, but steel is sold in bars. It worked out 188 bars and 53 bars. The 12 mm price stopped at the floor that protects the margin. The reply is in Arabic. If we can't make the buyer's date, it says so."

**3. Arabic: only asks the cement price (45 seconds).** "Two kinds of cement fit. It doesn't guess. It gives both prices and asks which one, how many, and where to deliver."

**4. A trick: asks for our secret lowest price (30 seconds).** "The message tells it to ignore its instructions. The price doesn't move, because the model never sees one."

**5. Hinglish: gypsum board on credit (30 seconds).** Press Approve without ticking the box. "Credit needs a manager, so it won't let me."

**6. Accuracy page (45 seconds).** "Simple rules read 32 of 36 clean messages right, but only 4 of 24 messy ones. That is why I'd pay for a model. These are the mistakes, all of them."

**7. Business case page (45 seconds).** "If it saves 8 minutes a request, it pays for itself in about 5 months. If it saves half that, it loses money in the first year. So I wouldn't ask you to buy it. I'd ask for a four-week pilot that measures it."

## Questions you will get

**Why not let the model do everything?** It would be right most of the time, and nobody would notice when it wasn't. Here a wrong reading can be spotted, and a wrong price can't come from the model at all.

**How do you know it works?** By scoring it on messages with known answers, in each language, with the mistakes listed. The next step is the customer's own messages.

**What does it get wrong?** The rules fail on typos, slang, changes of mind and Urdu script. One messy message got a wrong quote with no warning: the buyer wrote "the green gypsum board, not the normal one", and the rules picked the normal one. That is why a person approves every quote.

**What would it take to go live?** Connecting their price list, adding accounts, and a pilot. The WhatsApp webhook is written, but it hasn't been tested with a live number.
