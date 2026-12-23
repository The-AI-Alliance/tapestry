LM_EVAL_ADAPTER_DIR := contrib/Sanket-builds-lm-eval-adapter

.PHONY: lm-eval-adapter-demo
executables:: lm-eval-adapter-demo
lm-eval-adapter-demo::
	${UV_RUN} python ${LM_EVAL_ADAPTER_DIR}/run.py --profile ${LM_EVAL_ADAPTER_DIR}/fixtures/profile.json --results ${LM_EVAL_ADAPTER_DIR}/fixtures/results.json
