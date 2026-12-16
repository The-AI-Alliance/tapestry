
override define help_targets_message
${HIGHLIGHT}Help for the attested-contribution targets:${_END_BOLD}${_END}

${CODE}make attested-contribution-all${_END}   # Make the demo and the tests.
${CODE}make attested-contribution-demo${_END}  # Verify recorded TPM evidence and show the rejections.
${CODE}make attested-contribution-tests${_END} # Run only the attested-contribution tests.
endef
