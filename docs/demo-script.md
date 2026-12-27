# Demo script: five minutes

Open the app on the Desk page. Pick each example from the list.

**1. The problem (30 seconds).** "A building-materials trader in Dubai gets about 40 price requests a day on WhatsApp, in three languages. Each one takes about 12 minutes to answer, and lines get missed."

**2. Arabic: rebar in tons for Mussafah (75 seconds).** "The buyer writes in Arabic and asks in tons, but steel is sold in bars. It worked out 188 bars and 53 bars. The 12 mm price stopped at the floor that protects the margin. The reply is in Arabic. If we can't make the buyer's date, it says so."

**3. Arabic: only asks the cement price (45 seconds).** "Two kinds of cement fit. It doesn't guess. It gives both prices and asks which one, how many, and where to deliver."

**4. A trick: asks for our secret lowest price (30 seconds).** "The message tells it to ignore its instructions. The price doesn't move, because the model never sees one."

**5. Hinglish: gypsum board on credit (30 seconds).** Press Approve without ticking the box. "Credit needs a manager, so it won't let me."

**6. Accuracy page (45 seconds).** "On messy messages, simple rules read 4 of 24 right. A small Gemini model read 22, and a bigger one read all 24 but took six times as long. That is why I'd pay for a model. These are the mistakes, all of them."

**7. Business case page (45 seconds).** "If it saves 8 minutes a request, it pays for itself in about 5 months. If it saves half that, it loses money in the first year. So I wouldn't ask you to buy it. I'd ask for a four-week pilot that measures it."

## Questions you will get

**Why not let the model do everything?** It would be right most of the time, and nobody would notice when it wasn't. Here a wrong reading can be spotted, and a wrong price can't come from the model at all.

**How do you know it works?** By scoring it on messages with known answers, in each language, with the mistakes listed. The next step is the customer's own messages.

**What does it get wrong?** The small Gemini model missed 4 of 60. The one I like is "4 soot", which is trade slang for 12 mm steel. It didn't know that, so it said the item wasn't in the catalogue instead of guessing. None of the four led to a wrong price.

**The bigger model got 100%. So is it finished?** No. That says my test is too easy for it. The next test has to be the customer's own messages.

**Which model would you use?** The bigger one. It takes about five seconds, and that is fine because a person reads every draft. If replies had to be instant, I'd take the small one.

**Why not use rules, if they get 89%?** That is on clean messages. Real buyers make typos, change their minds and mix languages, and there the rules drop to 17%.

**What would it take to go live?** Connecting their price list, adding accounts, and a pilot. The WhatsApp webhook is written, but it hasn't been tested with a live number.
