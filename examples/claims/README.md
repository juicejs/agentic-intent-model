# Expense claims

An employee submits a claim. An approver checks the receipts and must decide within five working days. Approval and return both emit `ClaimDecided`, which stops the deadline for that claim. Only approval leads to payment.

If the deadline expires, Finance escalates the overdue claim. Escalation cannot satisfy the five-day requirement. Finance can work across claim owners only when paying approved claims or escalating overdue ones.

```bash
python3 ../check.py ../claims
```

The `.aim` file under `aim/claims/` is the model.
