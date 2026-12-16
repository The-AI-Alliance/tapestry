# This file is included in the top-level Makefile

.PHONY: attested-contribution-all attested-contribution-demo attested-contribution-tests

ATTESTED_CONTRIBUTION_DIR := contrib/revenue7-eng-attested-contribution

executables:: attested-contribution-all
attested-contribution-all:: attested-contribution-demo attested-contribution-tests

attested-contribution-demo::
	@echo "${INFO} Running the attested-contribution demo... ${_END}"
	uv run python ${ATTESTED_CONTRIBUTION_DIR}/run.py

attested-contribution-tests::
	@echo "${INFO} Running the attested-contribution tests... ${_END}"
	PYTHONPATH="${PWD}/${ATTESTED_CONTRIBUTION_DIR}" uv run python -m pytest ${ATTESTED_CONTRIBUTION_DIR}/tests -q
