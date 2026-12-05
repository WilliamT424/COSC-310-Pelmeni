Student: William Tang
Artifact: tests/test_authentication.py, tests/test_authorization.py, tests/auth_support.py, tests/conftest.py
Provenance label: AI-GENERATED
AI tool: Claude
Purpose: Generate the authentication and authorization test suite, including shared fixtures and helpers, for the customer login, JWT handling, and role-based access endpoints.
Influence: Used the AI-generated tests and fixtures as the basis for the test suite, then adjusted variable names and fixtures to match the authentication/authorization implementation.
Validation: Ran the tests locally with pytest and confirmed they passed, then checked that the tests covered valid and invalid logins, missing or invalid tokens, and unauthorized access. Confirmed the CI check passed.
PR or commit: PR #71 (commits 92d92d8, 94656eb)

Student: William Tang
Artifact: app/services/checkout_services.py, app/services/order_services.py, app/repositories/order_repository.py, app/schemas/order.py, app/main.py (checkout and order endpoints)
Provenance label: AI-ASSISTED
AI tool: Claude
Purpose: Get help designing and implementing checkout and initial order creation, including the order schemas, the checkout service logic, and the order endpoints.
Influence: Used AI suggestions for the structure of the checkout flow and the order schemas, and wrote and modified the code to fit the existing cart, customer, and repository layers.
Validation: Ran the checkout and order tests with pytest, tested the checkout endpoint manually, and checked that created orders were saved to data/orders.json. Confirmed the CI check passed.
PR or commit: PR #70 and PR #78 (commit c5dec31)

Student: William Tang
Artifact: frontend/app.js, frontend/auth.js, frontend/index.html, frontend/style.css
Provenance label: AI-ASSISTED
AI tool: Claude
Purpose: Get help building the frontend for restaurant browsing, login and JWT handling, customer accounts, cart, and checkout.
Influence: Used AI-generated code as a starting point for the pages and API calls, then edited it to match the backend endpoints and the existing page structure.
Validation: Ran the app locally and tested each flow in the browser (login, browsing, cart, checkout), checked that API calls matched the backend responses, and ran tests/test_frontend.py and the CI check.
PR or commit: PR #35, #78, #79 and #82


Student: Gurnoor Chawla
Artifact: app/main.py (user routes), app/schemas/user.py, app/services/user_services.py, app/repositories/user_repositories.py, data/users.json, tests/test_user_accounts.py, app/dependencies/dependencies.py, app/schemas/auth.py
Provenance label: AI-ASSISTED
AI tool: ChatGPT
Purpose: Help migrate customer account storage and API functionality to users with explicit customer, restaurant-owner, and admin roles, while maintaining account registration, profile updates, deactivation, and JSON persistence.
Influence: Used AI suggestions to shape the user schema, repository, service, routes, role handling, and tests. Public registration assigns the customer role; profile updates do not let users change their role.
Validation: Reviewed the account model, service/repository flow, route dependencies, JSON conversion, test fixtures, and related frontend references. Tests were not run for this change.
PR or commit: PR #62 (8f1c579)

Student: Gurnoor Chawla
Artifact: frontend/app.js, frontend/index.html, frontend/style.css
Provenance label: AI-ASSISTED
AI tool: ChatGPT (Codex)
Purpose: Bring the existing customer account frontend onto current main and connect it to the authentication API.
Influence: Used Codex to port the existing customer UI and generate the changes for password registration, sign-in, bearer-authenticated profile requests, and account deactivation.
Validation: Verified that the PR diff contained only the three frontend files. JavaScript syntax and the blocking flake8 check passed. Local pytest on Python 3.12 reported 157 passed and 4 expected failures. Browser interaction was not verified.
PR or commit: PR #79 (ed5fab3)

Student: Gurnoor Chawla
Artifact: app/repositories/menu_repositories.py, app/services/menu_services.py, tests/conftest.py, tests/test_cart.py, tests/test_orders.py, tests/test_menu_repository.py
Provenance label: AI-GENERATED
AI tool: ChatGPT (Codex)
Purpose: Move menu-item persistence into the menu repository and prevent concurrent writes within a single server process from losing updates.
Influence: Used Codex to implement repository-owned menu lookup, item ID allocation, and writes. Codex also updated the affected test fixtures and added a concurrent-write regression test.
Validation: The blocking flake8 check passed. Local pytest on Python 3.12 reported 158 passed and 4 pre-existing expected failures. The new test verified that concurrent additions received unique IDs and preserved existing items and unrelated menus. Verified that the branch had no frontend changes.
PR or commit: e5c41ea


Frontend implementation
Student(s): Nicki Gadirova
Artifact: frontend/app.js, frontend/index.html, frontend/style.css
Label: AI-ASSISTED
AI tool: ChatGPT (GPT-6)
Purpose: Generate and assist with implementing frontend functionality for shopping cart and orders features, including cart display, quantity updates, item removal, checkout, order history, and navigation.
Influence: AI-generated code and implementation suggestions were used and adapted in the frontend implementation
Validation: Manually tested the implemented functionality, including adding items to the cart, updating quantities, removing items, clearing the cart, checkout, and displaying completed orders. Verified that the frontend functionality worked as expected
PR or commit: Commit faea7d9 — Implement frontend cart and orders; PR #85

Pull Request description
Student(s): Nicki Gadirova
Artifact: Pull Request description for the frontend cart and orders implementation
Label: AI-GENERATED
AI tool: ChatGPT (GPT-6)
Purpose: Generate a structured pull request description summarizing the implementation, changes made, testing performed, and relevant notes.
Influence: The generated description was used/adapted to document the changes in the pull request.
Validation: Reviewed the description and verified that the described features and testing accurately reflected the implemented functionality.
PR or commit: PR #85, 78

Pull Request review descriptions/comments
Student(s): Nicki Gadirova
Artifact: Pull Request review descriptions/comments
Label: AI-ASSISTED
AI tool: ChatGPT (GPT-6)
Purpose: Help draft pull request review descriptions and comments, including feedback, explanations, and wording for code reviews.
Influence: AI suggestions were used to help formulate review comments and descriptions.
Validation: Reviewed the generated text before posting and ensured that it accurately reflected the code and my intended feedback.
PR or commit: PR #80, 79, 70

Tests for customer accounts implementation
Student(s): Nicki Gadirova
Artifact: test_customer_accounts.py
Label: AI-ASSISTED
AI tool: ChatGPT (GPT-6)
Purpose: Assist with developing test cases for customer accounts implementation, identifying relevant scenarios and expected behavior, and helping structure tests.
Influence: AI suggestions helped develop the tests, while the final tests were reviewed and incorporated into the project.
Validation: Reviewed the tests, ran them, and verified that their results were consistent with the expected behavior
PR or commit: PR #62

Student: Gurnoor Chawla
Artifact: app/main.py, app/schemas/delivery.py, app/services/delivery_services.py, app/repositories/delivery_repository.py, app/repositories/order_repository.py, app/services/order_services.py, app/services/checkout_services.py, tests/test_delivery.py, tests/test_orders.py, tests/test_authorization.py, pytest.ini
Provenance label: AI-GENERATED
AI tool: ChatGPT (Codex)
Purpose: Implement delivery creation, driver assignment, retrieval, dispatch, and completion while keeping delivery and order statuses consistent.
Influence: Used Codex to implement the delivery routes, schemas, service, and repository, and to store delivery state within the order record so both statuses can be saved atomically. Codex added a dedicated delivery test file and corrected the pytest import path for discovery outside the repository root.
Validation: The blocking flake8 check passed. Local pytest on Python 3.12 reported 175 passed and 4 expected failures. The tests exercised the delivery lifecycle, order status synchronization, and access control. After the pytest configuration update, discovery from the parent directory collected 179 tests.
PR or commit: Pending on feature/delivery-management

Student: William Tang
Artifact: app/main.py, app/schemas/customer.py, app/schemas/menu.py, app/services/cart_services.py, app/services/customer_services.py, tests/test_validation_regressions.py, tests/test_customer_accounts.py, README.md
Provenance label: AI-GENERATED
AI tool: Claude (Claude Code)
Purpose: Check the project against the workflow sequencing, historical data integrity and failure handling requirements, then fix the problems found and add regression tests.
Influence: Used Claude to reproduce the bugs and generate the fixes: rejecting null updates, validating customer data before saving, requiring an existing restaurant for carts, returning 409 for duplicate emails, and restricting order status updates to the order's owner. Claude also generated the regression tests, updated the duplicate registration test, and added the README limitation note and historical order data table.
Validation: Claude ran pytest locally: 336 passed and 4 expected failures. flake8 was not run locally, and the frontend was not tested in a browser.
PR or commit: commit fd62d5d on bug/workflow-reliability

Student: William Tang
Artifact: app/, frontend/, tests/, README.md, requirements.txt, pytest.ini, data/carts.json, .github/workflows/python-app.yml, .gitignore, .vscode/settings.json, PROVENANCE.md
Provenance label: AI-GENERATED
AI tool: Claude (Claude Code)
Purpose: Review the system against the final milestone's improvement criteria and refactor the weaknesses found.
Influence: Used Claude to move routes into routers, share JSON storage and locking across repositories, centralize error handling and validation, enforce the quantity limit and email checks, merge the two frontend sign-in flows, remove obsolete code, update tests, add regression tests, and document remaining limitations.
Validation: Claude ran pytest locally on Python 3.12 (350 passed, 4 expected failures) and flake8 on app and tests, and drove the main frontend flows in headless Chrome against temporary data.
PR or commit: Not yet committed

Student: William Tang
Artifact: app/, frontend/, tests/, README.md, .gitignore, PROVENANCE.md (merge of main into fix/architectural-refactoring)
Provenance label: AI-ASSISTED
AI tool: Claude (Claude Code)
Purpose: Resolve the merge conflicts between the architecture refactor and the user-role features added on main.
Influence: Used Claude to keep the refactored structure (routers, shared JSON storage, service exceptions) and port users, roles, authorization rules, the delivery queue, per-restaurant reports and the role-based frontend onto it. Claude also adapted the tests, removed the duplicated tests/test_customer_accounts.py and a duplicated test in tests/test_delivery.py, kept tests/test_persistence.py and tests/test_repository.py, and updated the README.
Validation: Claude ran pytest locally on Python 3.12 (macOS): 436 passed. flake8 on app and tests (max line length 127) was clean. Claude drove 32 UI checks in headless Chrome against temporary data, covering visitor, customer, restaurant-owner and admin workflows, and all passed. Not tested on Windows.
PR or commit: PR #112

Student(s): Nicki Gadirova
Artifact: Pull Request descriptions for PR #97 and PR #114
Label: AI-GENERATED
AI tool: ChatGPT (GPT-6)
Purpose: Generate structured pull request descriptions explaining the implemented functionality, user stories, technical changes, testing, and known limitations.
Influence: AI-generated descriptions were used as a starting point and reviewed to ensure they accurately represented the changes made in each pull request.
Validation: Reviewed the descriptions against the actual code changes, test results, and project requirements before submitting the pull requests.
PR or commit: PR #97, PR #114

Student(s): Nicki Gadirova
Artifact: tests/test_checkout_integration.py, tests/test_delivery.py, tests/test_orders.py, tests/test_authentication.py, tests/test_authorization.py, tests/test_persistence.py, tests/test_critical_workflows.py, and other related test files
Label: AI-ASSISTED
AI tool: ChatGPT (GPT-6)
Purpose: Assist with developing and improving automated tests for persistence failure handling, checkout behavior, order lifecycle, delivery operations, authentication, and role-based authorization.
Influence: AI suggestions helped identify test scenarios, structure test cases, simulate persistence failures, and verify expected application behavior. The tests were reviewed and adapted to the existing project implementation.
Validation: Ran the full test suite locally using pytest. The latest run collected 437 tests, all of which passed.
PR or commit: PR #97, PR #114
