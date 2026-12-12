---
name: project-kickoff
description: Use at the start of a new project, when adopting an existing repository, or when a requested change spans several steps. Create a concise kickoff note before implementation begins.
---

# Project Kickoff

## When to Use

Use this skill when starting a new project, adopting an existing repository, or planning a change that spans several steps and needs scope, sequencing, or acceptance criteria.

Do not use it for a small, well-defined one-file fix. Handle that request directly using the repository guidance that applies.

## Inputs

- The user's idea, request, or change description.
- The target repository path, if one was provided.
- Existing `AGENTS.md` and `README.md` files, plus other relevant project guidance.
- Available project files that identify the language, framework, commands, and current state.

If the target path is unclear, inspect only the current workspace and ask before choosing a different location.

## Steps

1. Confirm the repository root and inspect `git status` before making changes.
2. Inspect `git log` when the repository has commit history. Do not treat an empty history as an error.
3. Read the root `README.md` and `AGENTS.md` when they exist. Check relevant nested guidance before planning work in a subdirectory.
4. Identify the stack from files that exist, such as project manifests, lockfiles, build configuration, and source directories. Do not install tools to identify the stack.
5. Separate confirmed facts, working assumptions, and unknowns. Keep each assumption explicit and tied to the evidence available.
6. Ask the user only about an unresolved decision that would change the main design or make the work unsafe. Record other reasonable assumptions for correction.
7. Define the goal and in-scope work in observable terms.
8. List important out-of-scope work so the plan does not silently expand.
9. Write acceptance criteria that can be checked against files, behavior, or command output.
10. Break multi-step work into a small sequence. Include only stages needed for this request.
11. Identify risks, dependencies, and decisions that remain open. Do not present guesses as verified facts.
12. Review the note for consistency with the repository instructions and the user's request.

## Output

Write a short kickoff note in the location requested by the user. If no location was requested, present it in the conversation before creating a project document.

The note includes the current state, confirmed facts, assumptions, goal, scope, out-of-scope items, acceptance criteria, risks, and open decisions. For a small project, keep the note concise and omit empty sections.

## Constraints

- Do not install packages or tools as part of kickoff.
- Do not use credentials or expose secrets.
- Do not push, publish, deploy, or connect an external service.
- Do not overwrite user files. Inspect existing content and preserve it unless the user requested a specific change.
- Keep research proportional to the decisions it supports, and cite sources when external facts affect the plan.
- Follow the active harness permissions and request approval for irreversible or externally visible actions.
