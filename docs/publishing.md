# Publishing checklist

This repository is not on PyPI, and this file is a checklist for a later release. It does not mean a release has happened.

Do these before the first public release:

1. Re-check that the project name `esgq` is still free on PyPI. It was free when this version was written. Names can be claimed in the meantime.
2. Create the public git repository. `esgq` is a reasonable repository name. Confirm it is available in the account that will own it.
3. Put a real contact in [SECURITY.md](../SECURITY.md) and [CODE_OF_CONDUCT.md](../CODE_OF_CONDUCT.md). The placeholders there are intentional.
4. Tag `v0.1.0` only when it matches `esgq.__version__`.
5. Publish with a trusted publisher (GitHub Actions with PyPI's OIDC) or with `python -m build` and twine. Do not commit tokens.

Suggested build, from a clean checkout:

```bash
python -m pip install build twine
python -m build
twine check dist/*
```

The package name in `pyproject.toml` is `esgq`. The console scripts are `esgq` and `esgq-mcp`.

This tree does not include a publish workflow, a coverage badge, or a download badge, because those services are not set up.
