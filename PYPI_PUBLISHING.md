# PyPI Publishing Guide

Guide for publishing AeroForge to PyPI using Trusted Publishing.

## Overview

AeroForge uses **PyPI Trusted Publishing** (OIDC) — no API tokens stored in GitHub.

Trusted Publisher configuration is **separate** for TestPyPI and production PyPI. Each index requires its own Trusted Publisher entry and its own GitHub Environment.

## Prerequisites

### 1. PyPI Project Setup (production)

1. Create project on PyPI: https://pypi.org/manage/projects/new/
2. Project name: `aeroforge`
3. Configure **Trusted Publisher** in PyPI project settings:
   - Owner: `RehashVR`
   - Repository: `AeroForge`
   - Workflow: `publish.yml`
   - Environment: `pypi`

### 2. TestPyPI Setup (validation)

1. Create project on TestPyPI: https://test.pypi.org/manage/projects/new/
2. Project name: `aeroforge`
3. Configure **Trusted Publisher** in TestPyPI project settings:
   - Owner: `RehashVR`
   - Repository: `AeroForge`
   - Workflow: `publish.yml`
   - Environment: `testpypi`

> A pending Trusted Publisher does not reserve a project name until its first successful publication. Do not assume the name is available. If `aeroforge` is already controlled by an unrelated owner on either index, stop and report the conflict.

### 3. GitHub Environments

Create two environments in GitHub repository settings:

**Environment: `testpypi`**
- Protection rules: Required reviewers (1)
- Deployment branches: `master` (used by `workflow_dispatch`)

**Environment: `pypi`**
- Protection rules: Required reviewers (1)
- Deployment branches: tags matching `v*`

## Workflow: `.github/workflows/publish.yml`

The workflow is triggered by:

- **`workflow_dispatch`** (manual) → builds and publishes to TestPyPI (requires `testpypi` environment approval)
- **Release published** → builds and publishes to production PyPI (requires `pypi` environment approval and tag-version match)

Jobs:

1. **build** — builds wheel + sdist, installs the wheel, verifies version via `importlib.metadata.version("aeroforge")`, runs `twine check` and `sha256sum`.
2. **verify-tag-version** — only on release events; confirms the Git tag version matches `pyproject.toml`.
3. **publish-testpypi** — only on `workflow_dispatch`; publishes to TestPyPI using OIDC with `id-token: write`.
4. **publish-pypi** — only on release events; publishes to PyPI using OIDC with `id-token: write`.

`id-token: write` is scoped to the publishing jobs only (not the top-level workflow permission).

## Publishing Process

### 1. TestPyPI validation (manual dispatch)

```bash
# Ensure all changes committed on master
git status
git push origin master

# Trigger the workflow manually:
# https://github.com/RehashVR/AeroForge/actions/workflows/publish.yml
# Click "Run workflow" → branch: master
```

The build job runs first, then the `publish-testpypi` job pauses at the `testpypi` environment protection rule. A reviewer approves, then deployment proceeds via OIDC.

### 2. Production PyPI publication (via GitHub Release)

```bash
# Do NOT create the v1.0.1 tag until TestPyPI validation is complete.
# Create and push tag:
git tag v1.0.1
git push origin v1.0.1

# Create GitHub Release for the tag:
# https://github.com/RehashVR/AeroForge/releases/new
```

Publishing a GitHub Release triggers `publish-pypi`, which pauses at the `pypi` environment protection rule. After reviewer approval, deployment proceeds via OIDC.

## Verification

### After TestPyPI Publish

```bash
# Install runtime dependencies from PyPI first
python -m pip install numpy pandas pint gmsh mcp

# Install AeroForge wheel from TestPyPI without resolving deps from that index
python -m pip install \
  --index-url https://test.pypi.org/simple/ \
  --no-deps \
  --only-binary=:all: \
  aeroforge==1.0.1

# Verify
python -m pip check
python -c "from importlib.metadata import version; print(version('aeroforge'))"
```

### After PyPI Publish

```bash
pip install aeroforge==1.0.1
python -c "from importlib.metadata import version; print(version('aeroforge'))"
```

## Version Management

Current version in `pyproject.toml`: `1.0.1`.

For the next release after 1.0.1:
1. Update version in `pyproject.toml`
2. Update `CHANGELOG.md`
3. Commit
4. Tag: `git tag v1.0.2`
5. Push: `git push origin v1.0.2`
6. Create GitHub Release

## Troubleshooting

### "Trusted publisher not configured"

- Check PyPI / TestPyPI project settings → Trusted publishers
- Verify owner/repository/workflow/environment match exactly
- Environment name must match GitHub Environment name (`pypi` or `testpypi`)
- TestPyPI and PyPI require separate Trusted Publisher entries

### "Permission denied"

- Ensure `id-token: write` permission on the publishing job
- Check GitHub Environment protection rules
- Verify reviewer approval

### "Distribution already exists"

- Version already on the index — do not overwrite; investigate the conflict

### Build fails

```bash
# Test build locally
pip install build twine
python -m build
python -m twine check dist/*
sha256sum dist/*
```

## Security Notes

- **No API tokens** stored in GitHub secrets
- OIDC tokens are short-lived (20 min)
- Each publish requires manual approval via GitHub Environments
- Only tagged releases can publish to production PyPI
- TestPyPI is for testing only — not for production installs
- Do not print secrets or credentials

## Current Status (v1.0.1)

- GitHub repository: https://github.com/RehashVR/AeroForge
- Tag v1.0.0 created and pushed (do not modify)
- Tag v1.0.1: not created (pending TestPyPI validation)
- GitHub Release v1.0.0: published (do not modify)
- Wheel built: `aeroforge-1.0.1-py3-none-any.whl`
- Source dist built: `aeroforge-1.0.1.tar.gz`
- PyPI Trusted Publisher configured: not yet verified (manual step)
- TestPyPI Trusted Publisher configured: not yet verified (manual step)
- GitHub Environments `testpypi` and `pypi`: not yet verified (manual step)
- First publish to TestPyPI: pending (manual trigger after Trusted Publisher verified)
- First publish to PyPI: pending (via release after TestPyPI validation)