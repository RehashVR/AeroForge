# PyPI Publishing Guide

Guide for publishing AeroForge to PyPI using Trusted Publishing.

## Overview

AeroForge uses **PyPI Trusted Publishing** (OIDC) — no API tokens stored in GitHub.

## Prerequisites

### 1. PyPI Project Setup

1. Create project on PyPI: https://pypi.org/manage/projects/new/
2. Project name: `aeroforge`
3. Configure **Trusted Publisher** in PyPI project settings:
   - Owner: `RehashVR`
   - Repository: `AeroForge`
   - Workflow: `publish.yml`
   - Environment: `pypi`

### 2. TestPyPI Setup (Optional)

1. Create project on TestPyPI: https://test.pypi.org/manage/projects/new/
2. Configure Trusted Publisher:
   - Owner: `RehashVR`
   - Repository: `AeroForge`
   - Workflow: `publish.yml`
   - Environment: `testpypi`

### 3. GitHub Environments

Create two environments in GitHub repository settings:

**Environment: `testpypi`**
- Protection rules: Required reviewers (1)
- Deployment branches: `main` (or tags only)

**Environment: `pypi`**
- Protection rules: Required reviewers (1)
- Deployment branches: `tags` matching `v*`

## Workflow: `.github/workflows/publish.yml`

```yaml
name: Publish to PyPI

on:
  workflow_dispatch:
  release:
    types: [published]

permissions:
  id-token: write  # Required for OIDC
  contents: read

jobs:
  build:
    name: Build distribution
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install build
        run: pip install build
      - name: Build package
        run: python -m build
      - name: Upload artifacts
        uses: actions/upload-artifact@v4
        with:
          name: dist
          path: dist/

  publish-testpypi:
    name: Publish to TestPyPI
    needs: build
    environment: testpypi
    runs-on: ubuntu-latest
    if: github.event_name == 'workflow_dispatch'
    steps:
      - uses: actions/download-artifact@v4
        with:
          name: dist
          path: dist/
      - uses: pypa/gh-action-pypi-publish@release/v1
        with:
          repository-url: https://test.pypi.org/legacy/

  publish-pypi:
    name: Publish to PyPI
    needs: build
    environment: pypi
    runs-on: ubuntu-latest
    if: github.event_name == 'release' && startsWith(github.ref, 'refs/tags/v')
    steps:
      - uses: actions/download-artifact@v4
        with:
          name: dist
          path: dist/
      - uses: pypa/gh-action-pypi-publish@release/v1
```

## Publishing Process

### 1. Create Release

```bash
# Ensure all changes committed
git status

# Create and push tag (already done for v1.0.0)
git tag v1.0.0
git push origin v1.0.0

# Create GitHub Release (already done)
# Go to: https://github.com/RehashVR/AeroForge/releases/new
# Tag: v1.0.0
# Title: AeroForge v1.0.0
# Generate release notes
```

### 2. Automatic Publish

The `publish.yml` workflow triggers on:
- **Release published** → Deploys to PyPI (requires `pypi` environment approval)
- **Manual dispatch** → Deploys to TestPyPI (requires `testpypi` environment approval)

### 3. Manual Approval

When workflow runs:
1. GitHub pauses at environment protection
2. Reviewer approves in GitHub Actions UI
3. Deployment proceeds via OIDC to PyPI

## Verification

### After TestPyPI Publish

```bash
# Install from TestPyPI
pip install --index-url https://test.pypi.org/simple/ aeroforge==1.0.0

# Verify
python -c "from importlib.metadata import version; print(version('aeroforge'))"
```

### After PyPI Publish

```bash
# Install from PyPI
pip install aeroforge==1.0.0

# Verify
python -c "from importlib.metadata import version; print(version('aeroforge'))"
```

## Version Management

```bash
# Current version in pyproject.toml
# [project]
# version = "1.0.0"

# For next release:
# 1. Update version in pyproject.toml
# 2. Update CHANGELOG.md
# 3. Commit: git commit -am "Bump version to 1.0.1"
# 4. Tag: git tag v1.0.1
# 5. Push: git push origin v1.0.1
# 6. Create GitHub Release
```

## Troubleshooting

### "Trusted publisher not configured"

- Check PyPI project settings → Trusted publishers
- Verify owner/repository/workflow/environment match exactly
- Environment name must match GitHub Environment name (`pypi` or `testpypi`)

### "Permission denied"

- Ensure `id-token: write` permission in workflow
- Check GitHub Environment protection rules
- Verify reviewer approval

### "Distribution already exists"

- Version already on PyPI — bump version in `pyproject.toml`
- Delete and recreate release with new tag

### Build fails

```bash
# Test build locally
pip install build
python -m build
# Check dist/ contents
```

## Security Notes

- **No API tokens** stored in GitHub secrets
- OIDC tokens are short-lived (20 min)
- Each publish requires manual approval via GitHub Environments
- Only tagged releases can publish to PyPI
- TestPyPI for testing only — not for production installs

## Current Status (v1.0.0)

- [x] GitHub repository created: https://github.com/RehashVR/AeroForge
- [x] Tag v1.0.0 created and pushed
- [x] GitHub Release v1.0.0 created with artifacts
- [x] Wheel built: `aeroforge-1.0.0-py3-none-any.whl`
- [x] Source dist built: `aeroforge-1.0.0.tar.gz`
- [ ] PyPI Trusted Publisher configured (manual step)
- [ ] GitHub Environments `testpypi` and `pypi` created (manual step)
- [ ] `.github/workflows/publish.yml` created (this task)
- [ ] First publish to TestPyPI (manual trigger)
- [ ] First publish to PyPI (via release)

## Checklist for First PyPI Release

- [ ] Configure Trusted Publisher on PyPI project
- [ ] Configure Trusted Publisher on TestPyPI project
- [ ] Create GitHub Environment `testpypi` with required reviewers
- [ ] Create GitHub Environment `pypi` with required reviewers
- [ ] Add `.github/workflows/publish.yml` to repository
- [ ] Trigger workflow_dispatch to publish to TestPyPI
- [ ] Verify TestPyPI install works
- [ ] Create GitHub Release v1.0.0 (already done)
- [ ] Approve PyPI deployment in GitHub Actions
- [ ] Verify PyPI install works