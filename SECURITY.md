# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability in PharmaTrack, please report it responsibly by opening a private security advisory on GitHub or contacting the repository maintainer (`lasyamajeti0801`) directly rather than disclosing it publicly.

## Security Standards

- Never commit `.env` files, API tokens, database credentials, or private keys.
- All authentication endpoints use JWT with expiration/refresh and strong password hashing.
- Every protected API enforces server-side Role-Based Access Control (RBAC).
- Stock mutations execute inside database transactions with integrity checks preventing negative stock, expired medicine distribution, and duplicate transactions.
- Synthetic demonstration datasets are used exclusively; no real patient, prescription, or confidential customer records are stored.
- PharmaTrack does not provide medical prescriptions or clinical treatment recommendations.
