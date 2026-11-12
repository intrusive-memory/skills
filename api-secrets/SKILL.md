---
type: skill
name: api-secrets
description: Create, store and deploy secrets, API keys, tokens and key pairs without ever showing their values. Generate the value locally, store it in the macOS login Keychain, then set it on GitHub (as an intrusive-memory org secret, scoped to the repos that need it) and on Cloudflare (Worker secrets) by piping from the Keychain into the gh and cf CLIs. Use whenever a task needs a new secret, token, password, signing key, webhook secret, private/public key pair, or service credential; whenever a secret must be set, rotated or copied to GitHub Actions or a Cloudflare Worker; and on phrases like "create a secret", "add a token", "set the API key", "generate a key pair", "rotate the secret", "store it in the keychain", "make it an org secret", or "/api-secrets". Prefer this over making a new token inside each project's context.
---

# API secrets

One way to make every secret, for every project, so no value is ever shown, typed into a command line, written to a file in a repo, or lost.

The user's rule (2026-11-07): generate the value without printing it and store it in the Mac's Keychain. Then set it on GitHub or Cloudflare using the CLI and the Keychain reader. For keys, generate the private and public key and store them the same way. For Cloudflare permission problems, open a login window and the user signs in. GitHub secrets are org secrets in `intrusive-memory`, scoped to the repo that needs them unless several repos need them.

This sits under the global rule in `~/.claude/CLAUDE.md`: never echo, print or display a secret. Existence checks only.

## The rules

1. **Never print a value.** No `echo $SECRET`, no `cat` of a key, no `security … -w` whose output reaches the terminal, no `--body "$VALUE"` and no `--text`. A value only ever travels by pipe or process substitution, from the Keychain straight into the command that needs it.
2. **Never put a value in a command's arguments.** Arguments are visible in `ps` and land in shell history. The one exception is zsh's built-in `printf` feeding `security -i` (below): it's a builtin, so no process gets the value as an argument.
3. **The Keychain is the source of truth.** Every secret this skill touches has a Keychain item, and GitHub and Cloudflare get copies of it. To rotate a secret, change the Keychain item, then set it again everywhere it's used.
4. **Check before you create.** `security find-generic-password -s <name> >/dev/null 2>&1 && echo exists`. If the item exists, ask whether to reuse it or rotate it. Never overwrite one silently: `-U` updates in place.
5. **Scope as narrowly as the use.** A GitHub org secret is visible only to the repos named (`--visibility selected --repos …`), unless more than one repo needs it (see "GitHub"). A Cloudflare secret goes on the Worker that uses it, not on an account-wide store, unless several Workers share it.
6. **Record names, never values.** Write down the Keychain item name, the GitHub secret name and its repos, and the Worker and secret name in the project's notes (for example `cloud/PLATFORM_NOTES.md`). Never the value, a prefix of it, or its length when it's a password.

## Naming

Keychain items are generic passwords, with account `$USER` (stovak), service = label = the name:

- Lowercase snake case: `<service>_<purpose>[_<where>]`. The existing items show the pattern: `gemini_api_key_cloudflare`, `sequences_access_service_token`.
- Key pairs: `<name>_key` (the private key) and `<name>_pub` (the public key).
- Structured credentials (several fields from one issuer, such as a client ID and secret) are one item holding a JSON object, as `sequences_access_service_token` does (`client_id`, `client_secret`, `token_id`). Read fields with `jq -r .field` inside the pipe.

GitHub and Cloudflare secret names are upper snake case, and the same name in both places: `GEMINI_API_KEY`, `CLOUDFLARE_SEQUENCES_API_TOKEN`.

## 1. Generate and store

### A random secret (password, webhook secret, signing secret)

```sh
NAME=example_webhook_secret
security find-generic-password -s "$NAME" >/dev/null 2>&1 && { echo "$NAME exists"; exit 1; }
V=$(openssl rand -hex 32)
printf 'add-generic-password -U -a "%s" -s "%s" -l "%s" -w "%s"\n' "$USER" "$NAME" "$NAME" "$V" | security -i >/dev/null 2>&1
unset V
security find-generic-password -s "$NAME" >/dev/null 2>&1 && echo "stored $NAME"
```

`openssl rand -hex 32` is 256 bits. Use `-base64 48 | tr -d '\n'` when a service wants base64. Never use `$RANDOM`, `uuidgen` or a timestamp.

### A key pair (RSA by default; Ed25519 where the consumer accepts it)

PEM is multi-line, and a Keychain password can't hold newlines through `security -i`, so the PEM is stored base64-encoded on one line:

```sh
NAME=example_signing
K=$(openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 2>/dev/null | base64 | tr -d '\n')
printf 'add-generic-password -U -a "%s" -s "%s_key" -l "%s_key" -w "%s"\n' "$USER" "$NAME" "$NAME" "$K" | security -i >/dev/null 2>&1
P=$(printf '%s' "$K" | base64 -d | openssl pkey -pubout 2>/dev/null | base64 | tr -d '\n')
printf 'add-generic-password -U -a "%s" -s "%s_pub" -l "%s_pub" -w "%s"\n' "$USER" "$NAME" "$NAME" "$P" | security -i >/dev/null 2>&1
unset K P
security find-generic-password -s "${NAME}_key" -w | base64 -d | openssl pkey -noout -check
```

The last line prints only `Key is valid`. For Ed25519: `openssl genpkey -algorithm ed25519`.

Reading back (always into a pipe):

```sh
security find-generic-password -s "${NAME}_key" -w | base64 -d        # the private PEM, for a pipe only
security find-generic-password -s "${NAME}_pub" -w | base64 -d        # the public PEM: not secret, may be shown
```

A public key may be printed, committed or pasted into a dashboard. A private key never.

### A value someone else issues (API keys, tokens from a dashboard, keys GitHub generates)

Some secrets can't be generated here: third-party API keys (Gemini, OpenAI, ElevenLabs), GitHub App private keys (GitHub makes them and offers a `.pem` download), and Cloudflare API tokens made in the dashboard. For these:

- **A token or key shown once in a browser:** don't have it pasted into the chat. The user runs `! security add-generic-password -U -a "$USER" -s <name> -l <name> -w` themselves and pastes it at the prompt: with no value after `-w`, `security` asks for it, so it never appears in the conversation, the arguments or the history. Then check it exists.
- **A downloaded file (`.pem`, `.p8`, `.json`):** store it from the file without reading it into the conversation, then delete the file:
  ```sh
  F=~/Downloads/app.private-key.pem; NAME=example_app
  K=$(openssl pkey -in "$F" 2>/dev/null | base64 | tr -d '\n')   # also normalizes to PKCS#8
  printf 'add-generic-password -U -a "%s" -s "%s_key" -l "%s_key" -w "%s"\n' "$USER" "$NAME" "$NAME" "$K" | security -i >/dev/null 2>&1; unset K
  security find-generic-password -s "${NAME}_key" -w | base64 -d | openssl pkey -noout -check && rm -P "$F"
  ```
  Ask before deleting the download. For a non-key file such as a JSON credential: `K=$(base64 < "$F" | tr -d '\n')`.
- **A token an API returns once (for example a Cloudflare token created through `cf`):** capture the response into a variable, store the field with `jq`, and print only the id:
  ```sh
  R=$(cf … --json 2>/dev/null)   # the create call, found with `cf cli search`
  V=$(printf '%s' "$R" | jq -r '.value // .result.value')
  printf 'add-generic-password -U -a "%s" -s "%s" -l "%s" -w "%s"\n' "$USER" "$NAME" "$NAME" "$V" | security -i >/dev/null 2>&1
  printf '%s' "$R" | jq '{id: (.id // .result.id), name: (.name // .result.name)}'
  unset R V
  ```

## 2. GitHub: org secrets in `intrusive-memory`

`gh` reads the value from standard input when `--body` is left out, so the Keychain pipes straight in:

```sh
# One repo (the default)
security find-generic-password -s "$NAME" -w | gh secret set SECRET_NAME --org intrusive-memory --visibility selected --repos podcast-synchronized-worlds

# Several repos need it
security find-generic-password -s "$NAME" -w | gh secret set SECRET_NAME --org intrusive-memory --visibility selected --repos repo-a,repo-b

# Every repo needs it (CI-wide tooling)
security find-generic-password -s "$NAME" -w | gh secret set SECRET_NAME --org intrusive-memory --visibility all

# A key pair's private key, as PEM
security find-generic-password -s "${NAME}_key" -w | base64 -d | gh secret set SECRET_NAME --org intrusive-memory --visibility selected --repos <repo>
```

Then check by name: `gh secret list --org intrusive-memory | grep SECRET_NAME`, and for selected visibility, `gh api orgs/intrusive-memory/actions/secrets/SECRET_NAME/repositories --jq '.repositories[].name'`.

- **Choosing the scope.** Start with the one repo the task is in. Use more repos only when you know other repos use the secret now, not "might someday". Use `all` only for secrets every repo's CI uses. A secret that can write somewhere (a deploy token, a GitHub App key, a Cloudflare token with edit rights) should never be `all`: any workflow in any repo could read it. When widening an existing secret, add repos with `gh secret set … --repos <full list>` again; the list replaces the old one.
- **Workflows read it** the same way as a repo secret: `${{ secrets.SECRET_NAME }}`.
- **Permissions.** Org secrets need the `admin:org` scope. `gh auth status` lists the scopes. If it's missing, ask the user to run `! gh auth refresh -s admin:org`.
- **Dependabot or Codespaces** need their own copy: add `--app dependabot` or `--app codespaces`.
- **Never** `gh secret set --body "$V"` and never a repo-level secret (`--repo`) unless the user asks for one. Org secrets keep one place to rotate.

## 3. Cloudflare: Worker secrets with `cf`

Use the `cf` CLI, unless the project has a Wrangler configuration file (then `wrangler secret put NAME` reads standard input the same way). Discover commands with `cf cli search "<task>"`, not chained `--help` calls.

```sh
# A Worker secret, from the Keychain
cf workers secrets update SECRET_NAME --worker <worker> --body @<(security find-generic-password -s "$NAME" -w)

# A private key, as PEM
cf workers secrets update SECRET_NAME --worker <worker> --body @<(security find-generic-password -s "${NAME}_key" -w | base64 -d)

# One field of a JSON credential
cf workers secrets update SECRET_NAME --worker <worker> --body @<(security find-generic-password -s "$NAME" -w | jq -r .client_secret)
```

Then check by name only: `cf workers secrets list --worker <worker>` shows names and types, never values. Never use `--text`, which puts the value in the arguments and shell history.

- **Several Workers share a secret:** use Cloudflare's Secrets Store (account-level). Find its commands with `cf cli search "create a secret in the secrets store"`, and pass the value the same way, through `@<(…)`.
- **Permission errors** (`10000`, "Authentication error", a token without the right permission group): don't work around it with another token, and don't ask the user to paste one. Re-authenticate the `cf` profile in a browser. Run `cf auth create <profile>`, the active profile from `cf auth list` (find the exact command with `cf cli search "log in"` if this changed). Run it in the background so its browser window opens, and tell the user: "A Cloudflare login window is open; sign in and I'll continue." Wait for the command to exit, then retry.
- **An API token for CI** (for example a GitHub Actions deploy): create it scoped to the one account and the permission groups the job needs, store it in the Keychain as a token an API returns once (above), then set it as a GitHub org secret scoped to the repo, with the account id as its own secret next to it (as `CLOUDFLARE_SEQUENCES_API_TOKEN` and `CLOUDFLARE_SEQUENCES_ACCOUNT_ID` are).

## 4. Rotating

1. Generate the new value into the same Keychain item (`-U`), or store the newly issued one.
2. Set it again everywhere the project notes say it's used: the GitHub org secret, then the Cloudflare secret.
3. Revoke the old value at its issuer, if it has one (an API token, an App key).
4. Note the rotation date, never the value, in the project's notes.

## Checklist before saying "done"

- [ ] `security find-generic-password -s <name> >/dev/null && echo exists` says `exists` for every item.
- [ ] `gh secret list --org intrusive-memory` shows each GitHub secret, with the repos you meant.
- [ ] `cf workers secrets list --worker <worker>` shows each Worker secret.
- [ ] Nothing printed a value. Scroll the commands you ran: no `echo`, no bare `-w`, no `--body "$…"`, no `--text`.
- [ ] No downloaded secret file is left behind, and `git status` shows no key or token file.
- [ ] The project notes record the names and where each is set.
