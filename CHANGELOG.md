# Changelog

## 0.3.0

Add Hard 100, four local model runs, paired language scoring, per-answer evidence and offline verification. Keep previous datasets and historical scores intact.

## 0.2.0

Ship a second, 100-case bilingual dataset with optional category and language fields. Preserve original revisions, show per-category pass counts and include metadata in CSV. Add a local Qwen3.5 CPU experiment, reproducible report and grading replay tests.

## 0.1.2

Update Vitest to 4.1.12 and remove the old tinypool dependency. Restrict local host and browser write origins, reject remote plaintext OpenAI key transport, and keep echoed keys and non-finite provider metadata out of new results. Use Node 22 LTS for development.

## 0.1.1

Reject malformed provider output, separate grading failures and expose attempt, evaluation and total times. Add nearest-rank percentiles, partial-run warnings and CSV status.

## 0.1.0

Initial public MVP with bilingual datasets, multi-model execution, deterministic grading, run history and CSV/JSON export. The browser workflow uses local mocks. Live inference remains unverified.

## Release process

Each release has a Git tag matching the package version. For a bug fix, use a patch increment. For a new feature, use a minor increment. Individual development commits remain visible in Git history.

1. Review the diff, commit metadata, screenshots and staged files for private data. Run the checks in the README.
2. Add a changelog entry and update the version link in README.md. Commit those changes.
3. Run `npm version patch` or `npm version minor` from a clean main branch to commit the version and create the local tag.
4. Verify the release with `git show HEAD` and `git describe --tags --exact-match`. Push main and its annotated tag together with `git push --atomic origin main --follow-tags`.
