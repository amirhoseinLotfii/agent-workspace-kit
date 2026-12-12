# Project instructions

Read this file first. Keep changes small and scoped to the task.

## Start of work
- Run `git status` and `git log --oneline -5`. Read README.md and the stack files that exist (package.json, pyproject.toml, *.csproj).
- Separate facts, assumptions, and unknowns. Ask the user only about a decision that changes the main design; record every other assumption.
- For a new project or a multi-step change, use the `project-kickoff` skill before implementing.

## Rules
- Never commit secrets, tokens, cookies, or local settings.
- Do not install packages, use credentials, push, or publish without explicit approval.
- Do not overwrite or delete user files. Preserve existing changes.
- Report only what you ran. Never present an unrun test or an unchanged file as done.

## Finish
- Run the checks that apply to this project and report their real results.
- End with: what changed, what was verified, what is still open.
