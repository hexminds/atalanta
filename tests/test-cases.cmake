# test-cases.cmake — description data for every CTest case (single source).
#
# Each case is described by one atalanta_case_descr() record with five fields:
#   NAME        case name, exactly as registered by the CTest entry
#   GROUP       one of: Unit tests / Quality gates
#   PURPOSE     what behavior the case verifies
#   CONDITIONS  inputs, command line, expected files and driver scripts
#   RESULTS     pass criterion and the most likely meaning of a failure
#
# Format constraints (parsed by tests/gen_test_docs.py):
#   - one record per line, five fields in the order above, each quoted;
#   - no double quote, newline or ASCII semicolon inside a field;
#   - no ${...} sequences (CMake would expand them).
#
# Consumers: tests/gen_test_docs.py regenerates docs/test-cases.md; the CTest case
# test_docs_sync enforces two-way coverage. Add, rename or delete a case only with a
# matching change here.

atalanta_case_descr(NAME test_core GROUP "Unit tests" PURPOSE "Verify atalanta_greet output, exact-capacity fit, overflow and invalid arguments." CONDITIONS "tests/unit/test_core.c linked against atalanta_core; no external input." RESULTS "Pass when 7 checks report zero failures; a failure names the buffer-capacity contract that regressed.")
atalanta_case_descr(NAME test_opts GROUP "Unit tests" PURPOSE "Verify command-line parsing for help, version, greet, missing name, unknown option, unknown command and extra arguments." CONDITIONS "tests/unit/test_opts.c linked against atalanta_core; argv arrays are constructed in the test." RESULTS "Pass when 21 checks report zero failures; a failure means the CLI contract in high-level-design.md section 3 changed.")
atalanta_case_descr(NAME check_docs GROUP "Quality gates" PURPOSE "Verify document frontmatter, unique IDs, ADR numbering and index coverage, links, ID references and traceability." CONDITIONS "python tests/check_docs.py --selftest; the self-test builds a fixture in a temporary directory and injects one error per class." RESULTS "Pass when the repository check and every injected-error case are detected; a failure means the gate or the document framework drifted.")
atalanta_case_descr(NAME test_docs_sync GROUP "Quality gates" PURPOSE "Verify that every registered CTest case has a description and that docs/test-cases.md matches tests/test-cases.cmake." CONDITIONS "python tests/gen_test_docs.py --check." RESULTS "Pass when both directions match and the generated document is byte-identical; a failure means the registry or the generated file is stale.")
atalanta_case_descr(NAME doc_version_check GROUP "Quality gates" PURPOSE "Verify the commit lock: a body change must be accompanied by a version bump." CONDITIONS "python tests/doc_version.py --check; returns skipped outside a Git repository." RESULTS "Pass when every changed controlled document was bumped or is exempt; a failure names the document that must be bumped.")
atalanta_case_descr(NAME ai_index_check GROUP "Quality gates" PURPOSE "Verify that the generated session and task-card indexes match the directories." CONDITIONS "python tools/gen_ai_index.py --check." RESULTS "Pass when both indexes are current; a failure means a record was added or renamed without regenerating.")
atalanta_case_descr(NAME context_budget GROUP "Quality gates" PURPOSE "Verify the size ceilings of the startup reading set and per-file records." CONDITIONS "python tools/check_context_budget.py." RESULTS "Pass when status, handoffs, cards, AGENTS.md and the context map are within their ceilings; a failure means detail belongs in the log instead of the snapshot.")
atalanta_case_descr(NAME context_map_check GROUP "Quality gates" PURPOSE "Verify that docs/context-map.md matches the generator output." CONDITIONS "python tools/gen_context_map.py --check." RESULTS "Pass when the generated map is current; a failure means a heading or line range changed without regenerating.")
atalanta_case_descr(NAME format_check GROUP "Quality gates" PURPOSE "Verify that managed C and header files conform to .clang-format." CONDITIONS "python tools/format.py --check; skips with exit code 2 when clang-format is not installed." RESULTS "Pass when zero files differ; a failure lists the files to reformat; a skip means the tool is missing.")
