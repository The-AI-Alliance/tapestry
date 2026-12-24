# This file is included in the top-level Makefile

.PHONY: rulecard-privacy-all rulecard-privacy-demo rulecard-privacy-tests

RULECARD_PRIVACY_DIR := contrib/jmeyer7222-rulecard-privacy-check

executables:: rulecard-privacy-all
rulecard-privacy-all:: rulecard-privacy-demo rulecard-privacy-tests

# The demo exits 1 because its stand-in card is built to be flagged; that is expected.
rulecard-privacy-demo::
	@echo "${INFO} Running the rule-card privacy check demo... ${_END}"
	-uv run python ${RULECARD_PRIVACY_DIR}/run.py --demo

rulecard-privacy-tests::
	@echo "${INFO} Running the rule-card privacy check tests... ${_END}"
	uv run python -m pytest ${RULECARD_PRIVACY_DIR}/tests -q
