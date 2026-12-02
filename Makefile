.PHONY: test demo

test:
	python3 -m unittest -v
	python3 -m compileall .

demo:
	python3 demo.py
