# Expense claims

A small business process written out whole, in one file: three roles, the claim and its lines, the steps from handing in to payment, and the states a claim moves through. Each rule names what keeps it: the approval step makes sure nobody decides their own claim, the claim's amount must equal the sum of its lines, and a deadline sends a claim nobody decided within five working days to finance.

```bash
python3 ../check.py ../claims
```

The `.aim` file under `aim/claims/` is the model.
