# PharmaTrack Test Suites

- **Backend Unit & Integration Tests (`backend/tests/`)**: Run with `pytest` inside `backend/`. Cross-module procure-to-cash and cold-chain workflows live in `backend/tests/test_end_to_end_workflows.py`.
- **Frontend Unit & Component Tests (`frontend/src/**/*.test.ts*`)**: Run with `npm test` (Vitest) inside `frontend/`.
- **End-to-End Browser Workflow Tests (`frontend/e2e/`)**: Run with `npm run test:e2e` (Playwright + Chromium) inside `frontend/`.
