# PayLink – Account & Wallet Module Test Cases

## Module Information
- **Module Name:** Accounts & Wallet
- **Module Folder:** `src/accountswallet`
- **Testing Type:** Functional Testing
- **Testing Method:** API Testing using Swagger UI
- **Database:** SQLite

---

## 1. Account Registration

| Test Case ID | Test Scenario | Test Steps | Test Data | Expected Result |
|---|---|---|---|---|
| TC-ACC-01 | Register a new customer | Send POST request to `/accountswallet/accounts` | Valid name, unique phone, valid password | Account is created successfully with a wallet. |
| TC-ACC-02 | Register using an existing phone number | Register twice using the same phone | Existing phone number | Registration is rejected with an appropriate error. |
| TC-ACC-03 | Register with missing full name | Send registration request without full_name | Missing full_name | Request is rejected with validation error. |
| TC-ACC-04 | Register with invalid phone number | Send registration request with invalid phone format | Invalid phone | Request is rejected if phone validation is implemented. |
| TC-ACC-05 | Register with a short password | Send registration request with password shorter than 8 characters | `12345` | Request is rejected with validation error. |

## 2. Authentication

| Test Case ID | Test Scenario | Test Steps | Test Data | Expected Result |
|---|---|---|---|---|
| TC-AUTH-01 | Login with valid credentials | Send POST request to `/auth/login` | Correct phone and password | Login succeeds and an access token is returned. |
| TC-AUTH-02 | Login with incorrect password | Send login request | Correct phone, wrong password | Login is rejected with 401 Unauthorized. |
| TC-AUTH-03 | Login with unregistered phone | Send login request | Unregistered phone | Login is rejected with 401 Unauthorized. |
| TC-AUTH-04 | Access protected endpoint without token | Send GET request to `/auth/me` without authorization | No token | Request is rejected with 401 Unauthorized. |
| TC-AUTH-05 | Access protected endpoint with valid token | Login and use returned token | Valid access token | User information is returned successfully. |
| TC-AUTH-06 | Access endpoint with invalid token | Send request using an invalid token | Invalid token | Request is rejected with 401 Unauthorized. |

## 3. Account Management

| Test Case ID | Test Scenario | Test Steps | Test Data | Expected Result |
|---|---|---|---|---|
| TC-ACC-06 | Get own account information | Send GET request to `/accountswallet/accounts/me` | Valid customer token | Current user's account information is returned. |
| TC-ACC-07 | Get another user's account as a customer | Send GET request using another user's ID | Customer token | Request is rejected with 403 Forbidden. |
| TC-ACC-08 | Block an account as an unauthorized customer | Send POST request to the block endpoint | Customer token | Request is rejected with 403 Forbidden. |
| TC-ACC-09 | Verify an account as an admin | Send POST request to the verify endpoint | Admin token | Account verification level is updated successfully. |
| TC-ACC-10 | Access account information using an invalid user ID | Send GET request with a non-existing ID | Invalid user ID | Request is rejected with 404 Not Found. |

## 4. Wallet Management

| Test Case ID | Test Scenario | Test Steps | Test Data | Expected Result |
|---|---|---|---|---|
| TC-WAL-01 | View wallet balance | Send GET request to `/accountswallet/wallets/{user_id}/balance` | Valid customer token and user ID | Available and held balances are returned. |
| TC-WAL-02 | View wallet transactions | Send GET request to `/accountswallet/wallets/{user_id}/transactions` | Valid customer token and user ID | Wallet transaction history is returned. |
| TC-WAL-03 | Top up own wallet | Send POST request to the top-up endpoint | Valid amount | Wallet balance increases successfully. |
| TC-WAL-04 | Top up another user's wallet | Send POST request using another user's ID | Customer token | Request is rejected with 403 Forbidden. |
| TC-WAL-05 | Top up with a negative amount | Send top-up request | Negative amount | Request is rejected with validation error. |
| TC-WAL-06 | View wallet using non-existing user ID | Send GET request with invalid user ID | Non-existing ID | Request is rejected with 404 Not Found. |

---

## 5. Test Execution Summary

| Metric | Result |
|---|---|
| Total Test Cases | 27 |
| Passed | To be filled |
| Failed | To be filled |
| Not Executed | To be filled |
| Overall Status | Pending |

## 6. Notes
- All tests are performed through Swagger UI.
- Each test case should be executed independently.
- Actual results and execution status should be recorded after testing.
- Failed test cases should be reported and fixed before final submission.
- HTTP status codes should be checked against the actual API implementation.