# Contributing to PharmaTrack

Thank you for contributing to **PharmaTrack**. Please follow these guidelines to maintain clean engineering standards across all 100 roadmap tasks.

## Branching Strategy

- Always branch from an up-to-date `main` branch.
- Use descriptive feature branches matching the task number:
  - `feature/<NNN>-<short-slug>` (e.g., `feature/001-backend-foundation`, `feature/012-jwt-authentication`)

## Commit Conventions

Use Conventional Commits:
- `feat:` for new features
- `fix:` for bug fixes
- `test:` for tests
- `docs:` for documentation
- `chore:` for build/CI/maintenance

## Pull Request Process

1. Implement one roadmap task per branch and PR.
2. Add or update automated tests (`pytest`, `vitest`, or `playwright`).
3. Ensure linters, type checks, and tests pass locally.
4. Fill out every section of `.github/PULL_REQUEST_TEMPLATE.md`.
5. Squash-merge only after required CI checks pass.
