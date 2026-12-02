# Incidents

An incident register that keeps what was seen apart from what was concluded. An observation stays in the words it was reported in, a log file is kept as evidence with its fingerprint, and a cause carries its standing (suspected, confirmed or ruled out) with the observations it rests on. The one incident recorded here is a checkout outage; its cause was proposed by an assistant and is still only suspected.

```bash
python3 ../check.py ../incidents
```

The `.aim` files under `aim/incidents/` are the model. Files that end in `.entries.aim` hold what the collection records, and a line that ends in `— from: proposed by <name>, <date>` is a suggestion nobody has confirmed yet.
