"""Prompts finais (substituem os placeholders da seção 2.4). Saída sempre em JSON."""
from common import CATEGORIAS

SYSTEM_ZERO = ("You are an expert in software quality assurance and Python testing (pytest/unittest). "
               "You specialize in identifying flaky (non-deterministic) tests and fixing them.")
SYSTEM_CTX = ("You are a Senior QA Researcher specializing in flaky-test root-cause analysis for Python "
              "projects. You reason from execution evidence (stack traces, CI logs) and recent code history, "
              "and you always prefer fixes that remove the source of non-determinism over fixes that only hide it.")

OUTPUT_SPEC = f"""
Respond ONLY with a JSON object (no markdown fences) with these keys:
- "is_flaky": true or false
- "categoria": one of {CATEGORIAS}
- "root_cause": 1-3 sentences explaining the root cause
- "fix_type": "eliminates_cause" if the fix removes the source of non-determinism (e.g. mocking time, ordering, synchronization), or "masks_symptom" if it only avoids the failure (skip/xfail, looser timeout, removed assertion)
- "fixed_test_code": the COMPLETE corrected source of the test function (same name, valid Python), including any decorators
"""

ZERO_SHOT = """Analyze the code below, identify whether it exhibits flaky behavior and propose a deterministic fix.

<test_code>
{test_code}
</test_code>
""" + OUTPUT_SPEC

CONTEXT_AWARE = """Analyze the code, the CI/CD error trace and the recent change to the system. Diagnose the root cause of the instability and generate a deterministic fix patch.

<test_code>
{test_code}
</test_code>

<fixtures>
{fixtures}
</fixtures>

<ci_logs>
{ci_logs}
</ci_logs>

<diff_patch>
{diff_patch}
</diff_patch>
""" + OUTPUT_SPEC
