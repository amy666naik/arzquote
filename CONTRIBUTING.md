# Help make ArzQuote better

Three ways in, smallest first.

## Send a message it gets wrong

You don't need to write any code. Open the [demo](https://amy666naik.github.io/arzquote/) and type the way people really write, in English, Arabic, Hindi, Urdu or a mix. If it reads something wrong, [tell me](https://github.com/amy666naik/arzquote/issues/new?template=misread.yml).

Please make the message up, or change the names and numbers in a real one. Don't post anyone's phone number, address or tax number.

## Pick an open task

The [open issues](https://github.com/amy666naik/arzquote/issues) say what is wanted and which files to look in. Leave a comment before you start a big one, so that two people don't do the same work.

## Change the code

You need Python 3.12 or newer. No key and no model: the tests use a stand-in.

```bash
git clone https://github.com/amy666naik/arzquote
cd arzquote
python -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest -q
streamlit run app.py
```

Three rules keep the project honest:

1. **Prices come from code.** A change that lets a model write a price won't go in.
2. **The published scores match the code.** GitHub checks this on every change. If you improve how messages are read, use the `dev` messages to do it. The `test` and `hard` ones are there to measure, so please don't tune on them.
3. **Nothing real in the data.** Companies, buyers and prices are all made up.

If this is your first pull request, open it early, even half done, and say where you are stuck. I'm a student, so a reply can take a few days, but I read everything.
