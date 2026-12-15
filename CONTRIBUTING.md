# Contributing

Thanks for helping make this workshop better. Fixes, clearer lab text, new attack tests
and updates for new versions of the WAG draft are all welcome.

## Ground rules

- **This is teaching code.** Prefer the clearest correct version over the cleverest one.
  Every check in the authorization server should be easy to find, read and switch off in lab 7.
- **Follow the spec, and say which one.** When a change relies on a rule from the WAG draft
  or another RFC, cite the section in a code comment (for example `# §6.1`) and in
  `docs/spec-notes.md`. If you're unsure whether the draft requires something, open an
  issue first.
- **No real secrets.** Use the lab's demo values only. Never commit real tokens, keys or
  issuer credentials, even in examples.
- **Be kind.** Assume good intent, keep reviews about the code, and help newcomers.

## Getting set up

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest                       # all tests must pass
scripts/run-local.sh         # run the services for manual checks
```

## Making a change

1. **Open an issue** for anything bigger than a typo, so we can agree on the approach.
2. **Branch** from `main` with a short descriptive name, such as `fix/jti-cleanup` or
   `lab/dpop`.
3. **Add or update tests.** A new validation rule needs a test in `tests/test_attacks.py`
   that fails without it. A new flow needs a test in `tests/test_flow.py`.
4. **Update the docs that your change makes untrue:** the affected lab README, the
   attack table in `labs/07-attacks/README.md`, and `docs/spec-notes.md`.
5. **Run the labs you touched** by hand, command by command, the way an attendee would.
6. **Add a line to `CHANGELOG.md`** under `[Unreleased]`.
7. **Open a pull request** that explains what changed and why. CI must pass: unit tests and
   the Docker Compose end-to-end job.

## Style

- Python 3.11+, type hints on public functions, small functions over deep nesting.
- OAuth error codes and descriptions follow the draft: `error_description` says who must act
  (an AS administrator or the Platform).
- Lab text: short sentences, commands that can be copied and run as-is, and expected output
  shown where it helps.

## When the draft changes

When a new version of `draft-carleton-workload-authz-grant` comes out:

1. Note the version and date at the top of `docs/spec-notes.md` and in the README banner.
2. Update identifiers, claims and checks, with tests for each change.
3. Record the change in `CHANGELOG.md` and name the draft version it targets.

## Reporting security issues

This repository is deliberately not production code (see
[docs/spec-notes.md](docs/spec-notes.md#where-the-lab-differs-from-production)). If you
find a flaw in how the lab *teaches* a security rule, such as a check that is missing or
explained wrongly, open an issue. If you think you've found a problem in the WAG
specification itself, raise it with the draft authors at
https://github.com/pcarleton/draft-carleton-workload-authz-grant.

## License

By contributing, you agree that your contributions will be licensed under the
[MIT License](LICENSE).
