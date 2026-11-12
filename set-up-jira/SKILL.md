---
name: set-up-jira
description: "Set up the Atlassian Jira CLI (acli) on this machine and configure it for use. Use when the user asks to set up Jira, install the Jira CLI, configure acli, or connect Claude Code to Jira. Built up step by step."
type: skill
---

# /set-up-jira

Install and configure the Atlassian Jira CLI (`acli`) so it can be used from this machine.

This skill is built incrementally — steps are added one at a time as each is completed and verified.

## Step 1 — Install the Jira CLI (acli)

Install the Atlassian CLI via Homebrew:

```bash
brew tap atlassian/homebrew-acli
brew install acli
```

Then verify the install succeeded:

```bash
acli --version
```

If `acli` is already installed, `brew install acli` is a no-op — that is fine. If Homebrew is not present, stop and tell the user Homebrew is required first (`https://brew.sh`).

## Step 2 — Authenticate (`acli jira auth`)

First check whether the machine is already authenticated:

```bash
acli jira auth status
```

If it reports `✗ unauthorized`, log in using one of two methods.

**Method A — OAuth via browser (recommended for interactive machines).** Opens a
browser, no long-lived token to store:

```bash
acli jira auth login --web
```

This is an interactive login — if running it for the user, suggest they invoke it
themselves (e.g. type `! acli jira auth login --web` in the session) so the browser
flow completes on their machine.

**Method B — API token (headless / CI).** Create a token at
`https://id.atlassian.com/manage-profile/security/api-tokens`, then:

```bash
echo "$JIRA_API_TOKEN" | acli jira auth login \
  --site "yoursite.atlassian.net" \
  --email "you@example.com" \
  --token
```

The `--token` flag reads the token from **stdin** — never pass the token as a
command-line argument (it would leak into shell history and the process list). Prefer
piping from an env var or a file (`--token < token.txt`).

Verify either method succeeded:

```bash
acli jira auth status
```

Multiple accounts are supported — `acli jira auth switch` changes the active one and
`acli jira auth logout` signs out.

