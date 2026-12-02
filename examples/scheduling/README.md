# Shift scheduling

One rule of a roster app, with the reason for it written down beside it. A shift that starts Monday at 22:00 belongs to Monday, because that is what the night crew calls it. The notes that say so are entries in the model, linked to the requirement and the operation they explain, so whoever builds or reviews that operation gets them with it.

```bash
python3 ../check.py ../scheduling
```

The `.aim` files under `aim/scheduling/` are the model. Files that end in `.entries.aim` hold what the collection records, and a line that ends in `— from: proposed by <name>, <date>` is a suggestion nobody has confirmed yet.
