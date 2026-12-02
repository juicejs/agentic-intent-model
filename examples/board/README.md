# Board

A board's minutes as a model. One meeting is one file: who was there, what was decided, and who took on what. A decision is never edited; a later meeting replaces it and links back to it. The action an assistant suggested stays marked as proposed until someone confirms it.

```bash
python3 ../check.py ../board
```

The `.aim` files under `aim/board/` are the model. Files that end in `.entries.aim` hold what the collection records, and a line that ends in `— from: proposed by <name>, <date>` is a suggestion nobody has confirmed yet.
