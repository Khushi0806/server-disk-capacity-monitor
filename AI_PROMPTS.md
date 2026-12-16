# AI prompt and outcome record

These are concise records of prompts actually issued in this conversation, not unused templates. The original requests were longer; this summary preserves their requested scope and intent.

## 1. Initial project generation

**Prompt used:** “Create a complete, runnable Python Server Disk Capacity Monitor from scratch in the current workspace. Follow the Wissen campus assessment requirements for the four JSON-configured alert rules, input validation, deterministic CLI output, tests, sample inputs, README, AI prompt documentation, and verification. Implement and run the project rather than returning snippets.”

**Purpose:** Build the initial modular CLI, tests, sample files, and documentation.

**Outcome:** The project structure and four alert evaluators were created and the sample CLI and initial tests were run. The initial days-to-full calculation averaged only positive transitions. That was incorrect for an arithmetic average across the lookback transitions.

## 2. Assessment compliance audit

**Prompt used:** “Read the original Chandigarh assessment PDF as the source of truth. Audit the existing source, tests, configuration, README, and AI_PROMPTS against it requirement by requirement. Pay special attention to days-to-full growth averaging and ambiguities. Do not modify files; report statuses, issues, corrections, missing tests, and satisfied requirements.”

**Purpose:** Compare the existing implementation with the actual assessment rather than relying on the initial implementation brief.

**Outcome:** The audit identified positive-only days-to-full averaging, README omissions about AI use and corrections, output spacing differences, and missing tests. It also recorded that the PDF does not define mixed-growth averaging details or missing-transition treatment.

## 3. Corrections after audit

**Prompt used:** “Implement the genuine audit corrections without rebuilding the project. Average all valid days-to-full transitions, predict only when the resulting mean is positive, preserve missing-calendar handling, improve the one-page README, align output formatting, add exact CLI and missing edge-case tests, update this prompt record, then run the complete tests, sample CLI, help command, and report actual results.”

**Purpose:** Make focused corrections while preserving architecture and verify the result.

**Outcome:** The implementation now includes zero and negative changes in the days-to-full arithmetic mean and requires positive mean growth to predict. The formatter uses single-space field separators. Regression tests cover mixed, zero, and negative means; insufficient history; missing transitions; multiple hosts/rules; header-only CSV; and exact sample CLI output. README and prompt records were updated. Final command results are reported in the completion message.

## 4. Test coverage checklist audit

**Prompt used:** “Compare the complete source and current tests against the detailed loader, rule, formatter, and CLI coverage checklist. Categorize covered, partial, and missing cases; add only genuine gaps; make the smallest production fix only if a test exposes a real defect; then run the full test suite and report verified counts.”

**Purpose:** Add meaningful coverage for overlooked input validation, rule boundaries/state, ordering, and CLI error paths without duplicating existing tests.

**Outcome:** Added cases for CSV encoding/header/row edge cases, JSON schema and duplicate keys, additional rule-state boundaries, ID ordering, multi-host behavior, and CLI error handling. The audit exposed acceptance of duplicate JSON object keys, whitespace-equivalent CSV headers, and scientific notation in small rule values; those were corrected. Days-to-full alert context now displays whole days rounded down, with a test. One initially incorrect expected alert in a new independent-state test was corrected after the test run showed the rule had not rearmed. The complete suite is run and its final result is reported separately.
