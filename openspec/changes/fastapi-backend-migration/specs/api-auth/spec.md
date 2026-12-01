# Delta for api-auth

## ADDED Requirements

### Requirement: JWT Login

The system MUST expose a login endpoint that accepts a username/password pair and, on success, MUST return a signed JWT access token. The system MUST reject invalid credentials without revealing whether the username or the password was wrong.

#### Scenario: Successful login

- GIVEN a seeded user with valid credentials
- WHEN the client POSTs the correct username and password to the login endpoint
- THEN the response MUST be 200 with a JWT access token in the body

#### Scenario: Invalid credentials

- GIVEN a seeded user
- WHEN the client POSTs a wrong password
- THEN the response MUST be 401 with a generic authentication-failure message

### Requirement: Token Lifetime

Issued JWTs MUST expire 12 hours after issuance. The system MUST NOT issue or accept refresh tokens (explicit scope cut — expired tokens require a new login).

#### Scenario: Token expires after 12 hours

- GIVEN a JWT issued at time T
- WHEN a protected endpoint is called at T + 12h01m using that token
- THEN the response MUST be 401 (token expired)

#### Scenario: No refresh endpoint exists

- WHEN a client requests any `/auth/refresh`-style endpoint
- THEN the response MUST be 404 (endpoint does not exist)

### Requirement: Protected Route Contract

Every non-auth endpoint (`albaran-api`, `ocr-ingestion`) MUST require a valid, non-expired JWT in the `Authorization: Bearer` header. Requests without a token or with an invalid/expired/malformed token MUST be rejected before any business logic executes.

#### Scenario: Missing token rejected

- WHEN a client calls a protected endpoint with no `Authorization` header
- THEN the response MUST be 401

#### Scenario: Malformed or invalid-signature token rejected

- WHEN a client calls a protected endpoint with a tampered or malformed JWT
- THEN the response MUST be 401

#### Scenario: Valid token accepted

- GIVEN a valid, unexpired JWT
- WHEN a client calls a protected endpoint with it in `Authorization: Bearer`
- THEN the request MUST proceed to business logic

### Requirement: Single-User Seeding, No Self-Registration

The system MUST provide a CLI command to seed exactly one operator user (username + hashed password) directly against the database. The system MUST NOT expose any HTTP self-registration, password-reset, or user-management endpoint.

#### Scenario: CLI seeds a user

- WHEN an operator runs the seed CLI command with a username and password
- THEN a user record MUST be created with the password stored hashed (never plaintext)

#### Scenario: No public registration endpoint

- WHEN a client requests any `/auth/register`-style endpoint
- THEN the response MUST be 404 (endpoint does not exist)

## Open Items

- Password hashing algorithm (e.g. bcrypt/argon2) is an implementation detail left to `sdd-design`, not specified here.
