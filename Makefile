.PHONY: all test analyze clean fclean re

all:
	uv sync

test:
	uv run python -m student.benchmark.runner

lint:
	flake8 student/ --exclude=student/mcp_server.py

clean:
	rm -rf student/__pycache__ student/benchmark/__pycache__ 

fclean: clean
	rm -rf benchmark_results BENCHMARK_REPORT.md mbpp_solution.json

re: fclean all
