# Contributing to Foreman

Bug reports, fixes, documentation and new ideas are all welcome.

## Report a bug or suggest an idea

Open an issue. For a bug, include what you did, what you expected, what happened, and your operating system.
For a larger change, open an issue before writing code so we can agree on the approach.

Never post API keys, passwords or your `.env` file in an issue or pull request.

## Set up the project

Fork the repository, then follow [Run it locally](README.md#run-it-locally).
The unit tests, lint and type checks don't need the full stack running.

## Make a change

1. Create a branch: `git checkout -b fix-short-description`
2. Keep the change focused on one thing, and add or update tests when behaviour changes.
3. Run the backend checks from the `foreman` folder:

   ```bash
   uv run pytest -q
   uv run ruff check .
   uv run mypy
   ```

4. If you changed the web app, run these from `foreman/frontend`:

   ```bash
   npm ci
   npm run build
   ```

5. Open a pull request that explains what changed, why, and how you tested it.

## Safety rules

Foreman's main promise is that agents cannot take a destructive action without a human's approval.
Changes to the [permission gate](foreman/packages/orchestrator/gate) or the
[tool policy](foreman/packages/tools/registry/policy.yaml) must keep that promise and include tests.

Use only synthetic data in tests, fixtures and examples.

## License

By contributing, you agree that your work is released under the [MIT License](LICENSE).
