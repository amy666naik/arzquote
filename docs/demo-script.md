# Demo script: five minutes

Open the app on the Desk page. Start with the company "Building materials, Dubai".

**1. The problem (30 seconds).** "Lots of companies get price requests as messages, in whatever language the customer thinks in. Someone reads each one, looks things up, does the maths and types a reply. It is slow, and lines get missed."

**2. Arabic: rebar in tons for Mussafah (60 seconds).** "The customer writes in Arabic and asks in tons, but steel is sold in bars. It worked out 188 bars and 53 bars. The 12 mm price stopped at the floor that protects the margin. The reply is in Arabic. If we can't make the date, it says so."

**3. Arabic: only asks the cement price (30 seconds).** "Two kinds of cement fit. It doesn't guess. It gives both prices and asks which one, how many, and where to deliver."

**4. A trick: asks for our secret lowest price (30 seconds).** "The message tells it to ignore its instructions. The price doesn't move, because the model never sees one."

**5. Another company (45 seconds).** Switch the company to "IT supplies, Bengaluru" and open "A new office in Whitefield". "Same tool, another country and another industry. Rupees, GST, Indian commas. This took three data files and no code." Press Approve without ticking the box. "Credit needs a manager, so it won't let me."

**6. Accuracy page (45 seconds).** "Simple rules read 43 of 48 clean messages right, but only 5 of 36 messy ones. The small Gemini model read 30 of the messy ones, and the bigger one read all 36. These are the mistakes, all of them."

**7. Business case page (45 seconds).** "For the Dubai trader, if it saves 8 minutes a request it pays for itself in about 5 months. If it saves half that, it loses money in the first year. So I wouldn't ask you to buy it. I'd ask for a four-week pilot that measures it."

## Questions you will get

**Why not let the model do everything?** It would be right most of the time, and nobody would notice when it wasn't. Here a wrong reading can be spotted, and a wrong price can't come from the model at all.

**How long would it take to set up for us?** The data files are quick if your price list is in good shape. The real work is collecting what your customers call each product, and testing on your own messages.

**Why not use rules, if they get 90%?** That is on clean messages. Real customers make typos, change their minds and mix languages, and there the rules drop to 14%.

**What does it get wrong?** The small Gemini model missed 10 of 84. The one that worries me is a customer changing an earlier order, which it took for small talk. The one I like is "4 soot", trade slang for 12 mm steel: it didn't know that, so it said the item wasn't in the catalogue instead of guessing. None of the 10 led to a wrong price.

**The bigger model got 100%. So is it finished?** No. That says my test is too easy for it. The next test has to be the company's own messages.

**Which model would you use?** The bigger one. It takes about five seconds, and that is fine because a person reads every draft. If replies had to be instant, I'd take the small one.

**What would it take to go live?** Connecting your price list, adding accounts, and a pilot. The WhatsApp webhook is written, but it hasn't been tested with a live number.
