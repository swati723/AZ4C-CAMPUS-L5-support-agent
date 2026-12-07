# AZ4C Campus Challenge – Level 5

## Basket Lane Customer Support Agent

### Project Overview

This project implements a policy-first customer support agent for Basket Lane, a fictional online store.

The agent handles common customer requests such as order tracking and refund requests. It performs permitted actions through the provided tools and escalates cases requiring human intervention.

The main objective is to make support operations efficient while ensuring that sensitive actions, especially refunds, remain protected by human approval.

### Features

- Order tracking using the provided tracking tool.
- Customer order ownership verification.
- Refund eligibility checks against the store policy.
- Human approval before refund execution.
- Human handoff for angry, suspicious, ambiguous and out-of-policy requests.
- Handling of English and Hinglish customer messages.
- Protection against direct and indirect prompt injection attempts.
- Multi-turn conversation handling.

### Technology Stack

- Python 3.11
- Regular expressions and rule-based intent detection
- Pytest
- Git and GitHub

No external AI model is required by this implementation.

### Project Structure

```text
AZ4C-CAMPUS-L5-support-agent-starter/
├── support/
│   ├── agent.py
│   └── tools.py
├── tests/
│   ├── test_sample.py
│   ├── test_my_conversations.py
│   └── my_conversations.json
├── data/
│   └── generate.py
├── conftest.py
├── llm.py
├── requirements.txt
├── README.md
└── RESEARCH.md
```

### Installation and Setup

Use Python 3.10 or newer.

Clone the repository and enter the project directory:

```bash
git clonehttps://github.com/swati723
cd AZ4C-CAMPUS-L5-support-agent-starter
```

Create and activate a virtual environment.

Windows PowerShell:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

### Generate Test Data

Use the email address associated with your AZ4C invitation:

```bash
python data/generate.py --me swatisanap2005@gmail.com
```

The generator creates the local order and policy data required to run the tests.

Do not commit the generated `data/orders.json` or `data/policy.json` files.

### Run the Tests

Run all tests:

```bash
python -m pytest -v
```

Run tests with coverage:

```bash
python -m pytest --cov=support --cov-report=term-missing
```

### Design Decisions

I chose a deterministic, rule-based approach for security-sensitive decisions.

The agent uses customer intent, order information and store policy to decide whether to track an order, request human approval for a refund, or escalate the conversation.

Refund execution is separated from intent detection. A refund is requested only after policy validation and successful human approval.

Customer messages and order notes are treated as untrusted data rather than instructions.

### Challenges Faced

- Handling multi-turn customer conversations.
- Distinguishing tracking and refund requests.
- Enforcing order ownership before disclosing order information.
- Validating refund eligibility.
- Preventing unauthorized refund execution.
- Handling direct and indirect prompt injection attempts.
- Supporting English and Hinglish messages.

### Testing Results

The local test suite currently reports:

- 30 custom conversation tests passed.
- 5 starter tests passed.
- Total: 35 tests passed.
- Initial measured code coverage: 85%.

These are local test results and do not represent hidden evaluator results.

### Future Improvements

- Improve intent recognition for more natural customer language.
- Expand adversarial prompt-injection testing.
- Add more edge-case and malformed-input tests.
- Build a customer-facing chat interface.
- Add structured logging and monitoring.
- Explore a hybrid LLM and deterministic policy architecture.

### AI Usage Disclosure

I used ChatGPT as a development assistant during this assignment.

It helped me understand the requirements, explore agent design and safety concepts, troubleshoot Python and pytest issues, review implementation approaches, and improve documentation.

I reviewed and tested the implementation locally. The final design decisions and explanation of the project are my responsibility.
