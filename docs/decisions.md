# Design decisions

**The model reads and code does the pricing.** A language model is good at "do sau piece hara wala" and bad at being trusted with money. So it returns a product code, a quantity and a unit. Everything after that is ordinary code with tests.

**Replies come from templates.** A model would sound more natural. But then every reply would need its numbers checked again. With templates, each amount in the reply is the amount in the quote.

**There is a rules reader as well.** It gives the model something to beat, so there is a real answer to "why pay for AI?" It also keeps the desk running when the model is down.

**Every number has to end up somewhere.** The first test run showed a message with two products where the second one was skipped, and the quote looked fine. Now any number in the message that didn't make it into the quote raises a yellow note. It is a simple check, and it works with any reader.

**It asks instead of guessing.** "Cement rate?" fits two products. The reply shows both prices and asks which one.

**A person approves, and the log remembers.** It stores who approved, when, and whether they changed the reply. In a pilot, the share of replies sent without a change is the quickest sign of whether the tool is any good.

**There are two test sets.** On clean messages alone, the rules look good enough. The messy set is what shows they aren't.

## For a real customer, next

1. Test it on their own messages, with names and numbers removed.
2. Connect prices and stock to their system instead of a file.
3. Add accounts and roles, so that a manager's approval is really a manager's.
4. Read the whole conversation, so that "same as last time" works.
5. Add a search step once the catalogue is too big for one prompt.
