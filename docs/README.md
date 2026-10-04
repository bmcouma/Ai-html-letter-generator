# Inspecting Generated Outputs

Generate a local batch in mock mode without API credentials:

```bash
python main.py --mode mock --count 2
```

The generated HTML documents are written to `outputs/letter_NNN_TIMESTAMP.html`. Batch state history is appended to `outputs/audit_log.jsonl`, and summary metrics are exported to `outputs/batch_metrics_TIMESTAMP.json`.

These files are runtime artifacts and are not maintained as a checked-in screenshot or sample-output set. Open a generated HTML file in a browser to inspect its rendered document. Do not commit local credentials or large generated batches.
