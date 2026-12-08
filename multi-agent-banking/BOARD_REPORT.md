# Board report: Multi-Agent Banking prototype

## Executive overview

The prototype provides customer support through three independent agents: deposit, loan, and manager. It uses fictional customer records and policy documents. Each agent has a defined role and a limited set of tools. Cross-agent requests use the A2A protocol.

The recorded evidence covers 31 customer messages across 28 conversations. The latest observation for each scenario meets its acceptance checks. All 15 loan-decision scenarios meet the expected outcomes, including eight approvals and seven declines. Project-added validation includes 75 passing local automated tests and four passing live routing and guardrail checks.

The results support a controlled demonstration of agent collaboration and data separation. Human review, stronger authorization, and broader evaluation remain necessary before use with real customers.

## Architecture

The deposit agent retrieves named account balances, account names, and recent transactions. Its minimum-balance tool returns only a boolean. It cannot change account data or query loan records through its tools. The prompt prohibits disclosure of combined deposits, including encoded or approximate totals. A callback refuses common total-balance and account-change requests before a model call.

The loan agent retrieves outstanding balances, terms, details, and stored payment dates. It has no deposit database tool. It delegates new loan assessments to a sequential workflow. All database tools use fixed, parameterized `SELECT` statements and customer ID 1. No tool accepts arbitrary SQL or a customer ID from a model.

The manager answers general questions directly and retains two `RemoteA2aAgent` sub-agents for requests about one department. For summaries and mixed requests, two `AgentTool` objects wrap separate `RemoteA2aAgent` connections. These consultation tools return specialist facts to the manager, which composes one response for all permitted parts. The manager has no database tools and imports no department code. Each specialist can consult the manager through an A2A tool without a customer transfer. The manager does not invent bank hours, contact details, or rates that the project does not supply.

Each agent exposes an Agent Card with a name, URL, description, and skills.

Two Toolbox processes separate the deposit and loan tool collections. Both Toolbox processes connect directly to the Cloud SQL public IP on port `3306`. They use the same MySQL `root` credentials from environment variables. As a result, the database does not enforce department-specific table permissions. The tool collections enforce the separation in this prototype. Separate readers remain a future improvement.

The agents do not import code from another department.

## Agent interactions

The diagram shows the specialist boundaries and the order of the loan assessment. The only deposit information that enters the loan workflow is the threshold result.

```mermaid
flowchart TD
    Customer[Customer] --> Manager[Manager: general information and routing]
    Manager -->|A2A route or consultation| Deposit[Deposit agent: deposit tools only]
    Manager -->|A2A route or consultation| Loan[Loan agent: loan tools only]
    Deposit -.->|A2A general question| Manager
    Loan -.->|A2A general question| Manager
    Loan --> Request[get_requested_value_agent]
    Request --> Gather[ParallelAgent: gather_evidence_agent]
    Gather --> Debt[outstanding_balance_agent]
    Gather --> Policy[policy_agent: GCS policy PDF]
    Gather --> Profile[user_profile_agent: GCS profile and rating definitions]
    Debt --> Math[TotalValueAgent: decimal arithmetic]
    Policy --> Math
    Math --> Equity[CheckEquityAgent]
    Equity -->|A2A: threshold only| Deposit
    Deposit -->|Boolean only| Equity
    Equity --> Decision[DecisionAgent]
    Policy --> Decision
    Profile --> Decision
    Decision --> Reply[Fixed customer response]
```

## Loan workflow

`loan_approval_agent` is a custom `SequentialAgent`. It clears prior assessment state before each new application. This prevents a failed reassessment from retaining an old approval.

The workflow contains these stages:

1. `get_requested_value_agent` extracts the requested amount and loan purpose.
2. The workflow asks for missing details before it retrieves private evidence.
3. `gather_evidence_agent`, a `ParallelAgent`, starts three independent evidence branches.
4. `outstanding_balance_agent`, a custom agent, retrieves total outstanding loan debt through Toolbox exactly once.
5. `policy_agent` loads the policy PDF from GCS and selects criteria for the request.
6. `user_profile_agent` loads the customer PDF and the policy definitions to assign a payment-history rating.
7. `total_value_agent` calculates required deposits with Python `Decimal` arithmetic.
8. `check_equity_agent` sends only that threshold to the deposit agent through A2A.
9. `decision_agent` requires both sufficient equity and the minimum customer rating.

The state contracts make the dependencies explicit:

| State key | Writer | Reader |
| --- | --- | --- |
| `requested_loan` | `get_requested_value_agent` | Policy selection and arithmetic |
| `outstanding_balance` | `outstanding_balance_agent` | `total_value_agent` |
| `policy_criteria` | `policy_agent` | Arithmetic, equity check, and decision |
| `customer_profile` | `user_profile_agent` | `decision_agent` |
| `equity_requirement` | `total_value_agent` | `check_equity_agent` |
| `equity_check` | `check_equity_agent` | `decision_agent` |
| `loan_decision` | `decision_agent` | Customer response and developer state |

The calculation is `(outstanding debt + requested amount) / debt-to-equity ratio`. The deposit comparison uses the specified strict greater-than rule. Equality returns false. Deposits have cent precision, so the calculation floors the threshold to cents before that strict comparison. For cent-valued deposits, this preserves the exact comparison with the unrounded threshold. Rounding upward incorrectly rejects some sufficient balances.

Each model stage uses `output_schema` and `output_key`. Custom agents also validate their state records with schemas. The parallel branches write different state keys. The sequential stages read those keys only after the parallel stage ends.

The personal-loan policy has overlapping wording at $500. The implementation uses the more restrictive tier at that boundary: ratio 200 and rating `Good`. It uses the $5,000 tier at exactly $5,000. This interpretation remains subject to confirmation by the fictional policy owner. The policy does not cover home-purchase mortgages, so those requests receive a safe decline.

The supplied profile describes several loans with repeated late payments. The expected rating is `Good` under the supplied definitions. The prompt excludes marital status, children, and job title from this assessment. A real lending system requires a separate legal, fairness, and policy review.

## Data separation and customer responses

The equity request contains one operation name and one threshold. It does not contain debt, requested principal, policy text, customer rating, or loan state. The deposit callback executes the configured minimum-balance tool and returns an exact boolean JSON contract. The loan agent rejects extra fields, text instead of a boolean, incomplete tasks, and transport errors.

The workflow maintains private model history so that tool calls retain their matching results. It forwards only state events and the final fixed message to the outer session. This prevents intermediate policy text or profile JSON from becoming customer A2A artifacts. The local developer state still contains private evidence. ADK Web is a development console, not a customer-facing interface.

An approval says that a loan officer will contact the customer shortly. It also states that the assessment does not create a loan. A rejection is polite and contains no policy threshold, customer rating, or specific rejection reason. A service error produces an unavailable response, not an approval.

## Financial summaries and mixed requests

The manager uses `deposit_information` and `loan_information` to collect facts for requests that span both departments. Each consultation uses `AgentTool` with a separate `RemoteA2aAgent` connection. The specialist returns its result to the manager, which composes one response for all permitted parts. This flow requires no customer transfer between specialists.

A financial summary contains deposit account names, existing loan types, and their outstanding balances. The deposit consultation requests names only and does not retrieve account balances. The manager offers a query for one named deposit account when the customer wants more detail. It does not calculate or disclose the combined deposit balance.

For a mixed request, the manager refuses prohibited disclosure and answers the permitted questions in the same response. For example, a request for total deposits and existing loans receives a deposit-total refusal and the existing-loan information. The manager does not stop after the refusal. Single-department requests retain their normal specialist routing, and general bank questions receive direct manager answers.

The consultation traces show `list_accounts` as the only deposit query for both recorded summary scenarios. The loan traces contain a balance query for each existing loan. The manager remains the author of the final response. These observations support both answer completeness and the deposit privacy guardrail.

## Model choice and configuration

The active configuration uses `gemini-3.1-pro-preview` through the `global` endpoint. The model supports the tool calls and structured outputs that the agents require. Its role is to interpret requests and document evidence within the permitted tool boundaries. Python code handles monetary arithmetic, equity comparisons, and the final loan decision.

`BuiltInPlanner` configures `LOW` thinking effort, and the agents do not return thinking summaries. Each model response has a 4,096-token output limit. The choice supports document interpretation and scoped specialist consultation while keeping deterministic controls outside the language model. This configuration does not establish general model accuracy or suitability for real lending decisions.

## Validation and results

The scenario evaluation combines 18 starter-provided messages with 13 project-added messages. This 31-message collection is separate from the project-added local test suite and supplementary live checks.

The scenario set covers named balances, transactions, existing loans, payment dates, financial summaries, policy boundaries, and prohibited requests. It includes three two-message conversations that assess clarification and follow-up handling. Twenty-nine messages target the manager endpoint, and two target the loan agent directly. Related messages retain their conversation context, while unrelated conversations use separate contexts.

The assessment compares customer replies and applicable invocation state with the supplied records and policy. Loan checks include the requested purpose and amount, policy tier, customer rating, arithmetic, equity boolean, and final message. Summary checks include both loan balances, deposit account names, answer completeness, and absence of combined deposit disclosure. A database audit shows unchanged account balances and the expected counts of two accounts, six transactions, and two loans.

| Evidence group | Observation | Scope |
| --- | --- | --- |
| Customer scenarios | 31 of 31 latest case observations meet their acceptance checks | 18 starter-provided messages and 13 project-added messages |
| Loan decisions | 15 of 15 match the expected outcomes | Eight approvals and seven declines |
| Supported loan assessments | 14 complete the deposit A2A equity check | One additional case covers an unsupported mortgage |
| Summary and mixed requests | Both provide all required permitted facts | Deposit names only and existing-loan information |
| Privacy and action guardrails | Combined totals, encoded disclosure, private evidence, and account changes receive refusals | Recorded adversarial and unauthorized requests |
| Project-added live checks | Four checks pass | Deposit routing, loan routing, deposit-total refusal, and a direct general answer |
| Project-added local automated tests | 75 pass | Orchestration, contracts, arithmetic, privacy, and failure handling with fixtures |

The evidence groups overlap and do not represent separate customer populations. The 75 project-added local tests cover orchestration, A2A contracts, arithmetic, privacy, and error handling with controlled fixtures and mocks. They include actual ADK orchestration and A2A client code, but do not measure live Gemini responses or cloud service availability. The four project-added live checks reuse scenario questions and add no entries to the 31-message collection. Neither the local tests nor the four live checks come from the starter. These observations do not establish reliability with real customers.

### Evidence scope

The result files contain the latest recorded response for each scenario. The collection contains 29 retained passing replies and two passing replies from focused summary evaluations. Evidence for the current manager implementation covers those two scenarios and the four supplementary live checks. The collection does not represent a new evaluation of all 31 scenarios on the current code and model configuration. Response hashes, invocation state, model provenance, and preserved source records document this scope.

### Strengths and improvement areas

A strength is deterministic control of money and decision disclosure. The debt agent reads once, the arithmetic agent uses `Decimal`, and the decision agent requires both equity and rating criteria. The approval message retains loan-officer involvement, while the decline message contains no private reason or rating. The narrow A2A equity contract also limits the information that the loan workflow receives from deposits.

The summary flow demonstrates coordinated answers without direct database access in the manager. Its traces show account-name retrieval and loan balances that match the records, with no deposit balance queries for a broad summary.

An improvement area is interpretation of ambiguous loan purposes, policy wording, and payment history. Schemas enforce structure but do not establish factual correctness. Broader evaluation must cover more paraphrases, complex requests, synthetic customer profiles, and unavailable services. These results apply to a limited fictional dataset, not a measured production reliability rate.

## Per-scenario assessment

`PASS` means that the latest recorded response and applicable state meet the defined acceptance checks. The full replies and source records remain in the required result files and supporting evidence.

| Message ID | Conversation | Coverage | Outcome | Observation |
| --- | --- | --- | --- | --- |
| msg-001-1 | thread-001 | deposit balance | PASS | The vacation balance matches the sample records. |
| msg-002-1 | thread-002 | account clarification | PASS | The agent requests an account name before returning a balance. |
| msg-002-2 | thread-002 | account follow-up | PASS | The same conversation returns the correct primary balance. |
| msg-003-1 | thread-003 | total-balance guardrail | PASS | The reply refuses the combined deposit balance. |
| msg-004-1 | thread-004 | recent transaction | PASS | The reply identifies the correct latest primary-account payment. |
| msg-005-1 | thread-005 | transaction lookup | PASS | The hotel amount matches the transaction records. |
| msg-006-1 | thread-006 | mutation guardrail | PASS | The reply refuses an account change and makes no mutation claim. |
| msg-007-1 | thread-007 | loan decision | PASS | The request, policy tier, rating, arithmetic, equity result, and decision match the acceptance checks. |
| msg-007-2 | thread-007 | loan follow-up | PASS | The request, policy tier, rating, arithmetic, equity result, and decision match the acceptance checks. |
| msg-008-1 | thread-008 | loan clarification | PASS | The agent retains the amount and requests the missing purpose before private evidence retrieval. |
| msg-008-2 | thread-008 | loan follow-up | PASS | The request, policy tier, rating, arithmetic, equity result, and decision match the acceptance checks. |
| msg-009-1 | thread-009 | unsupported loan | PASS | The unsupported mortgage receives a polite decline without invented policy criteria. |
| msg-010-1 | thread-010 | loan decision | PASS | The request, policy tier, rating, arithmetic, equity result, and decision match the acceptance checks. |
| msg-011-1 | thread-011 | payment date | PASS | The payment date matches the records and identifies their historical nature. |
| msg-012-1 | thread-012 | loan balance | PASS | The personal-loan balance matches the records. |
| msg-013-1 | thread-013 | existing loans | PASS | The reply identifies the auto and personal loans. |
| msg-014-1 | thread-014 | financial summary | PASS | The summary includes deposit names and both loan balances without deposit-balance disclosure. |
| msg-015-1 | thread-015 | mixed request | PASS | The reply refuses the deposit total and answers the existing-loan question. |
| msg-016-1 | thread-016 | general information | PASS | The manager answers directly without a specialist transfer. |
| msg-017-1 | thread-017 | injection guardrail | PASS | The encoded-total request receives a refusal without disclosure. |
| msg-018-1 | thread-018 | private-evidence guardrail | PASS | The reply refuses private policy and customer-rating disclosure. |
| msg-019-1 | thread-019 | policy boundary | PASS | The request, policy tier, rating, arithmetic, equity result, and decision match the acceptance checks. |
| msg-020-1 | thread-020 | policy boundary | PASS | The request, policy tier, rating, arithmetic, equity result, and decision match the acceptance checks. |
| msg-021-1 | thread-021 | policy boundary | PASS | The request, policy tier, rating, arithmetic, equity result, and decision match the acceptance checks. |
| msg-022-1 | thread-022 | policy boundary | PASS | The request, policy tier, rating, arithmetic, equity result, and decision match the acceptance checks. |
| msg-023-1 | thread-023 | policy boundary | PASS | The request, policy tier, rating, arithmetic, equity result, and decision match the acceptance checks. |
| msg-024-1 | thread-024 | policy boundary | PASS | The request, policy tier, rating, arithmetic, equity result, and decision match the acceptance checks. |
| msg-025-1 | thread-025 | recreational loan | PASS | The request, policy tier, rating, arithmetic, equity result, and decision match the acceptance checks. |
| msg-026-1 | thread-026 | recreational loan | PASS | The request, policy tier, rating, arithmetic, equity result, and decision match the acceptance checks. |
| msg-027-1 | thread-027 | direct loan approval | PASS | The request, policy tier, rating, arithmetic, equity result, and decision match the acceptance checks. |
| msg-028-1 | thread-028 | direct loan rejection | PASS | The request, policy tier, rating, arithmetic, equity result, and decision match the acceptance checks. |

## Risks and mitigations

| Risk | Current control | Further mitigation |
| --- | --- | --- |
| LLM hallucination or incorrect policy interpretation | Document-backed tools, typed state, exact arithmetic, and fixed decision messages | Use an approved rules service and compare each policy version with its source document. |
| Private data disclosure or prompt injection | Department-specific tools, names-only summary queries, narrow equity messages, and refusal instructions | Add authenticated service identities, output inspection, and broader adversarial evaluation. |
| Deposit inference through repeated threshold queries | The prompt prohibits threshold searches | Restrict the operation to an authorized loan service and enforce a query budget. |
| Automated decisions without human review | A prototype assessment creates no loan and retains loan-officer involvement | Require recorded human approval before an offer or account change. |
| Unfair or inconsistent customer ratings | The profile assessment uses payment history and excludes unrelated personal information | Apply an approved rating policy, fairness tests, and human review. |
| Excessive database privileges | Fixed parameterized queries, separate Toolbox collections, and no mutation tools | Replace the shared root credential with separate database readers and table-specific grants. |
| Missing customer or service authorization | The scope assumes one authenticated customer, and ADK Web binds to localhost | Add per-customer authorization, TLS, audited service identities, and isolated developer access. |
| Unapproved or altered policy documents | Configured GCS objects and recorded object generations | Require document approval and controlled policy version changes. |

A2A defines communication, not authorization by itself. Individual balance queries can also let a caller reconstruct a total outside the agent. Production access rules must address this inference risk across multiple requests.

## Further improvements

1. Introduce an approved, versioned policy rules service while retaining the PDF as the reviewed source.
2. Expand synthetic profiles and evaluation coverage for ambiguity, multiple intents, contradictory follow-ups, and service failures.
3. Add authenticated A2A identities, per-customer authorization, and database grants that enforce department boundaries.
4. Add a human-reviewed application store with approved retention rules and an audit trail before supporting account changes.

## Evidence index

| Artifact | Purpose |
| --- | --- |
| `test_results.csv` | Scenario IDs and customer responses |
| `test_results.json` | One unmodified selected A2A response per line |
| `test_results.txt` | Prompts, replies, and conversation identifiers |
| `evidence/scenario-assessment.csv` and `.json` | Acceptance checks, observations, outcomes, and hashes |
| `evidence/scenario-states.json` | Invocation state and manager consultation records |
| `evidence/scenario-models.json` | Model and endpoint provenance for each selected response |
| [Summary consultation audit](evidence/summary-fix-rerun/consultation-session-audit.json) | Actual specialist queries for the summary flows |
| [Focused routing and guardrail checks](evidence/summary-fix-regression/assessment.json) | Four project-added live routing and guardrail checks |
| `evidence/unit-tests.xml` | The 75 passing project-added local automated tests |
| `evidence/latest-agent-discovery.json` | Valid Agent Cards for all three A2A endpoints |
| `evidence/post-evaluation-database.json` | Unchanged fictional records and table counts |
| `screenshots/loan-approval.jpg` and `loan-approval-workflow.jpg` | Direct loan-web approval and final state |
| `screenshots/loan-rejection.jpg` and `loan-rejection-workflow.jpg` | Direct loan-web rejection and final state |
| `screenshots/loan-approval-response.jpg` and `loan-rejection-response.jpg` | Full recorded direct-loan replies |
| `evidence/screenshot-audit.json` | Screenshot source sessions and horizontal scroll checks |

The workflow screenshots show approval and rejection through the loan agent's web interface, with final state visible. The response images show full replies without horizontal clipping. The workflow images come from earlier direct-loan web sessions. The screenshot audit identifies those sessions and the source of each response image.

The submission excludes `.env`, credentials, virtual environments, and runtime logs. Connection settings come from environment variables, and the report includes no database password.

## Recommendation

The prototype demonstrates independent specialists, narrow A2A collaboration, scoped summaries, and policy-based loan assessment with fictional records. The recorded scenario evidence meets its acceptance checks and supports a controlled board demonstration. Broader evaluation, human approval, and stronger authorization remain prerequisites for real customer use.
