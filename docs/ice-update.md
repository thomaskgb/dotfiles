# ice-update

Rebuilds the ICE ("in case of emergency") KeePass vault from the shadow vault
and copies it to every backup location that is reachable.

- **Source of truth**: entries tagged `ICE` in shadow. ICE is a generated copy:
  never edit it by hand, each run rebuilds it from scratch.
- **ICE vault**: KDBX4, passphrase only (no YubiKey, no keyfile), Argon2id with
  256 MiB memory, so it opens on a phone and in KeeWeb.
- **Config**: `My Drive/mission-control/_config/ice-update/config.toml`, see
  [ice-update.example.toml](ice-update.example.toml). It holds paths only.

## Usage

```bash
ice-update                    # dry run: tagged titles and destinations
ice-update --apply            # build, verify, replace every reachable copy
ice-update --yubikey-slot 1   # shadow uses slot 1 instead of the config's
ice-update --retune --apply   # re-measure the Argon2 iterations
```

Needs `keepassxc-cli` (the `keepassxc` cask) and `uv`.

What `--apply` does:

1. Checks the YubiKey is plugged in and waits for it if not. No touch
   needed: slot 2 answers by itself, and a touch types a one-time code from
   slot 1 instead.
2. Asks for the shadow master password, exports shadow as XML into memory
   and keeps the entries tagged `ICE`. History and the recycle bin are
   skipped.
3. First run: asks for the new ICE passphrase twice and refuses fewer than
   7 words. Later runs: asks once and checks it opens the existing ICE vault
   before anything is written.
4. Reads each attachment through a named pipe, so it never lands on disk.
   Each attachment re-opens shadow, so each one costs a few seconds.
5. Builds ICE in memory, keeping entry and group UUIDs, fields, notes, TOTP
   and attachments.
6. Per destination: writes a temp file next to the target, reopens it with
   the passphrase and checks every entry, field and attachment, copies the
   old file to `ice.kdbx.prev`, then swaps the new one in atomically.
7. Writes a run record (titles, counts, sha256, destinations, no secrets) to
   `~/.local/state/ice-update/run-<stamp>.json`.

Exit codes: `0` done, `1` error or a destination failed, `3` only one copy
was written (ICE must never live in one place only).

## Test

```bash
tests/ice-update/test_ice_update.py
```

Builds throwaway vaults in a temp folder (password-only, no YubiKey) and runs
the dry run and `--apply` end to end. Never touches a real vault.
