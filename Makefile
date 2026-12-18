.PHONY: test prose-test
test: prose-test

prose-test:
	python3 -B -m unittest test_dadeumsae
