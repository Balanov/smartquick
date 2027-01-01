`run.py` is supposed to write the word frequency table `top_words.csv` from the text file `input.txt`, but the table it produces is wrong. Fix `run.py` so that running `python run.py` in the working directory writes the correct table. Edit only `run.py`; do not change `input.txt`.

Counting rules:

- A word is a maximal run of letters (A-Z, a-z). Every other character — spaces, line breaks, punctuation, digits — only separates words and is never part of a word.
- Words are compared case-insensitively and written in lowercase.
- `top_words.csv` has the header line `word,count` followed by the 12 most frequent words, one per line. Rows are ordered by count from high to low; words with the same count are ordered alphabetically. Words are written as plain text, without quotes or escaping.

For example, the text `Cats, cats! and CATS.` contains three occurrences of `cats` and one of `and`, so counting it would give the rows `cats,3` and `and,1`.