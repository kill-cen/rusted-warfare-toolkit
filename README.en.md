# Rusted Warfare Toolkit (rwkit)

A local toolkit for *Rusted Warfare*: a memory scanner/editor plus an
economy-integrity anti-cheat prototype, wrapped in a Tkinter app.

## What it does

- **Memory tools** — scan for a value, narrow candidates, rewrite or freeze it.
  Pure `ctypes` on Windows; a Frida script covers Android/emulators.
- **Economy guard** — instead of trusting the number in memory, recompute it
  from map data:

  ```
  expected(t) = start_credits + income_rate × elapsed − spend + earn
  ```

  Checked every 0.5 s or 1 s. Negative values, values over the cap and
  unreasonable jumps are rejected; the expected value can be written back.
- **Hardening** — pattern scan, SHA-256 code-integrity baselines, state
  snapshots, JSONL audit logs (optional HTTP POST).
- **Explanation assistant** — deterministic stats plus an optional local
  OpenAI-compatible model that only explains results and falls back to a
  template when unavailable. The model never makes decisions.

## Quick start

```bash
python scripts/rw_app.py              # five-tab Tkinter app
python scripts/rw_cheat_cli.py        # memory scanner CLI
python scripts/rw_money_guard.py --demo
python scripts/rw_summary.py guard.jsonl
python -m unittest discover -s tests -v
```

On Windows you can double-click `run_app.bat` or `run_gui.bat`.

## Layout

```
rwkit/       library: memory, economy, guard, adapters, signature,
             integrity, snapshot, report, summary, assistant
scripts/     CLI / GUI / guard / Frida entry points
examples/    sample map profile, feed and event stream
tests/       unittest suite
docs/        architecture and release notes
```

## Design notes

- Deterministic rules decide; the local model only explains.
- Demo, file and process-memory sources share one `CreditSource` interface.
- 52 unit tests; CI runs on Ubuntu and Windows (Python 3.9 and 3.12).
- MIT licensed.

See [README.md](README.md) for the full Chinese documentation.
