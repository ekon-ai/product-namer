---
description: Iteration 4 - run(), main(), full setup_logging
---

@AGENTS.md Implement orchestration and CLI in agent.py.

1. `setup_logging()` - full version:
   - request_id = uuid4()[:8]
   - ConsoleHandler to stdout (level from argument)
   - RotatingFileHandler("errors.log", 5MB, 3 backups, utf-8) on DEBUG
   - Format with [req:{request_id}]
   - In file_format add %(exc_info)s

2. `run(url, *, num=None)` - if num is None - get_num_suggestions(). Chain: fetch -> extract -> suggest. If < num - repair call with exclude + num=needed. If still < num - ValidationError. Return exactly num items as list[dict].

3. `main()` - argparse: --url (required), --num (int), --json, --pretty, --log-level. Exit: 0 success, 1 agent error, 2 config error. print to stderr for user, logger.error with exc_info=True for file.

4. Add `if __name__ == "__main__": sys.exit(main())`

DO NOT touch: openai_module.py.
Verify: `python -m product_namer.agent --url <URL>` works.