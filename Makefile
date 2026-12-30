.PHONY: test demo

test:
	python3 -m unittest -v
	node --check web/app.js

demo:
	python3 server.py --demo
