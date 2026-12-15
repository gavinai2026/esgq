## Summary

What changed, and why a questionnaire user would care.

## Checks

- [ ] `ruff check .` and `ruff format --check .`
- [ ] `mypy`
- [ ] `pytest`
- [ ] Docs updated if the schema, CLI, or grounding rules changed
- [ ] No live model calls added to the default tests
- [ ] Sample data is still fictional

## Notes

List any grounding behavior that changed, including cases that now return `needs_input`.
