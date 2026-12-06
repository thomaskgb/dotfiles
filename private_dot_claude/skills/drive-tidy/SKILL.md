---
name: drive-tidy
description: Sort loose files out of the Google Drive root and the iCloud inbox - file company invoices into their quarter folder, tag them by whether they already reached Yuki, and move everything else to an inbox. Use when the user says "tidy my drive", "clean up my drive folder", "file my invoices", "drive cleanup", or asks about the monthly check for invoices that never got downloaded from Gmail.
---

# Drive tidy

Sorts loose files out of two inboxes into the company invoice archive.

- Script: `~/.local/bin/drive-tidy` (source of truth is chezmoi; logic only)
- Rules: `My Drive/mission-control/_config/drive-tidy/rules.toml`, in Google
  Drive, not in the public dotfiles repo. Data only. Every key is documented in
  `docs/drive-tidy-rules.example.toml` in the dotfiles repo.
- Personal notes: read
  `~/Library/CloudStorage/GoogleDrive-*/My Drive/mission-control/_config/claude/drive-tidy.local.md`
  first. It names the company, the household, the Yuki address and the Gmail
  label used below. Never copy its contents back into this repo: it is public.
- Ledgers: `~/.local/state/drive-tidy/run-*.json`

## Running it

Always dry-run first and show the user the plan before applying.

```bash
drive-tidy                 # dry run, prints the plan
drive-tidy --apply         # perform the moves, writes a ledger
drive-tidy --undo ~/.local/state/drive-tidy/run-<stamp>.json
```

To change what goes where, edit `rules.toml` in Drive, then dry-run again.

## What it does

| Source | Handling |
|---|---|
| Google Drive root | Swept empty. Invoices filed, the rest to `_inbox/<year>-Q<n>/` |
| iCloud `~/…/CloudDocs/_inbox` | Only receipts already named `YYYYMMDD_Vendor.pdf` are taken; everything else is left where it is |
| `My Drive/_inbox` | Re-audited every run, so anything filed there by mistake gets rescued |
| `invoices/_review` | Also re-audited, so a decision recorded in the rules takes effect on the next run |

Any PDF that is byte-identical to something already in the archive is routed to
`_review/_duplicates` rather than filed twice - this catches re-downloads and
copies dropped into an inbox by hand.

`match.leave_alone` holds document types whose home has not been agreed yet.
Files matching it are never moved. **Ask rather than guess**: the user would
rather answer a question than find a document filed somewhere invented.

Duplicates are moved to `_review/_duplicates`, never deleted, unless the user
explicitly asks for a deletion after the md5 match has been shown to them.

**Not everything that arrives belongs to the company.** Household bills are
addressed to the household, and booking one as a business cost is a real error.
The `household` routes divert those before any invoice logic runs.

The reliable test is **who the invoice is addressed to**, not which vendor sent
it (`match.addressed_to_company`). If the text names neither the company nor its
VAT number, it is probably not a company cost - ask rather than filing it into a
quarter folder. Photographed receipts carry no text at all, so they cannot be
checked this way and are taken on trust from the filename the user gave them.

Non-invoice finance paperwork (annual accounts, payroll, withholding tax, share
options, social contributions, VAT, bank) is routed by the `finance` rules.

Before adding a route, look inside the target folders rather than only at the
top level of the finance folder: a destination two levels down is easy to miss.

The share-option folder receives files whose names the vendor reuses across
different grants. When a name already exists there with different bytes, the
incoming file goes to `_review` rather than being suffixed `_2`, because the
suffix would destroy any way of telling the two grants apart.

Invoices are renamed `YYYYMMDD_Vendor.pdf` and filed by **invoice date**, not
save date, into `invoices/<year>/Q<n>`. Anything whose vendor or date cannot be
determined goes to `invoices/_review/` rather than being guessed at.

## Working rules

- Always dry-run and show the plan before `--apply`.
- Every run is reversible; if something looks wrong afterwards, `--undo` the
  whole run rather than patching up individual files.
- Invoice date beats save date. A bill saved in July can be a January invoice.

## Tags

- **`yuki`** (yellow, index 5) - already at Yuki: came via Lucy, or was CC'd to
  the company's Yuki inbox address. Anything Lucy mails is in Yuki automatically.
- **`to_upload`** (red, index 6) - filed, but the user still has to upload it.

`to_upload` is therefore the to-do list at VAT time.

Tag names are deliberate, not colour names. The colour index must match the
table in the script: writing `Yellow\n6` produces a tag *named* yellow that
Finder draws in **red**, which is how the first pass went wrong.

## Refresh the Yuki index before every run

The script cannot reach Gmail. You can. Do this first, every time, or invoices
that reached Yuki via Lucy since the last run get tagged red by mistake.

1. Search Gmail for Lucy mail since the last refresh (the date is in the index
   file, and the script prints it):

   ```
   from:noreply@app.getlucy.ai after:YYYY/MM/DD
   ```

   Each hit carries the invoice as an attachment whose filename matches the file
   on disk exactly, plus `Leverancier:` and `Factuurdatum:` in the body. Collect
   the attachment filenames.

2. Add anything CC'd straight to Yuki, which bypasses Lucy entirely: search
   `to:` or `cc:` the Yuki inbox address from the personal notes.

3. Merge into `~/.local/state/drive-tidy/yuki-index.json`, keeping what is
   already there:

   ```json
   {"refreshed": "2026-08-31", "filenames": ["invoice-0001.pdf", "..."]}
   ```

While you have the mail open, note any Lucy message saying the invoice came
"zonder bijhorende PDF via Peppol" - those exist only inside the Lucy web app
and no automation can retrieve them. Report them to the user as a fetch-by-hand
list.

`yuki.seed` in the rules is the snapshot taken when the archive was first
sorted. It stays as a fallback for when the index file is missing.

## Monthly check for invoices that never arrived

Some invoices reach Lucy over Peppol with no PDF attached, and some vendors send
a link rather than a file. These can never be downloaded automatically, so the
monthly job should list them for the user to fetch by hand.

Search Gmail over the company label named in the personal notes for PDF
invoices from the last 35 days, and compare against what is filed in the
quarter folders, in both directions.
