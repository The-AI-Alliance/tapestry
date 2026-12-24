override define help_targets_message
${HIGHLIGHT}Help for the rule-card privacy check targets:${_END_BOLD}${_END}

${CODE}make rulecard-privacy-all${_END}   # Make all the following targets.
${CODE}make rulecard-privacy-demo${_END}  # Run the check on the built-in three-site stand-in data.
${CODE}make rulecard-privacy-tests${_END} # Run only the rule-card privacy check tests.
endef
