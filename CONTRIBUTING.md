# Contributing to PulseBoard

Thank you for your interest in contributing to PulseBoard!

## Development Setup

1. Fork the repository and create a feature branch from `main`:
   ```bash
   git checkout -b feat/your-feature-name
   ```
2. Follow the setup steps in [README.md](./README.md) to run both the FastAPI backend and the Vite React frontend locally.

## Quality Standards

Before opening a pull request, please ensure all checks pass:

- **Backend**:
  - `pytest` passes with no skipped or failing tests.
  - All new endpoints define explicit Pydantic request/response models and HTTP status codes.
- **Frontend**:
  - `npm run typecheck` passes under TypeScript `strict: true`.
  - `npm test` passes, including the automated `axe-core` accessibility suite.
  - `npm run build` succeeds cleanly.
  - Interactive UI changes remain fully keyboard-accessible and maintain WCAG 2.1 AA color contrast.

## Pull Request Checklist

- [ ] Clear description of the problem solved and approach taken
- [ ] Unit/integration tests added or updated
- [ ] Accessibility verified (keyboard navigation + screen reader labels)
- [ ] Documentation updated where applicable
