#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pykeepass>=4.1,<5"]
# ///
"""End-to-end test for ice-update against throwaway vaults.

Builds a password-only "shadow" with tagged and untagged entries, attachments,
TOTP and a tagged entry in the recycle bin, then runs ice-update in dry-run
and --apply mode and checks the result. Needs keepassxc-cli on PATH. Never
touches a real vault: everything lives in a fresh temp directory.

Run: tests/ice-update/test_ice_update.py
"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from pykeepass import PyKeePass, create_database

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "dot_local/bin/executable_ice-update"

SHADOW_PW = "shadow-test-pw-Q7"
ICE_PP = "orbit velvet canyon pickle lantern marble frost"
ARGON2ID = b"\x9e)\x8b\x19V\xdbGs\xb2=\xfc>\xc6\xf0\xa1\xe6"

# Every secret value in the fixture. None of these may appear in plaintext in
# any file the run leaves behind.
SECRETS = {
    "cf_pw": "cf-Secret-Password-111",
    "cf_codes": "CF-RECOVERY-AAAA-BBBB-CCCC",
    "cf_otp_seed": "JBSWY3DPEHPK3PXPCFSEED",
    "gmail_pw": "gmail-Secret-Password-222",
    "gmail_note": "gmail backup codes 1111 2222 3333",
    "apple_pw": "apple-Secret-Password-333",
    "apple_key": "APPLE-RECOVERY-KEY-XYZW",
    "bank_pw": "bank-Untagged-Password-444",
    "bin_pw": "trashed-Tagged-Password-555",
}
ATT_CF = os.urandom(150_000)                     # binary, not compressible
ATT_APPLE = b"Apple recovery sheet\n" + SECRETS["apple_key"].encode()
ATT_BANK = b"untagged attachment " + SECRETS["bank_pw"].encode()

failures = []


def check(cond, msg):
    print(("  ok    " if cond else "  FAIL  ") + msg)
    if not cond:
        failures.append(msg)


def make_shadow(path):
    kp = create_database(str(path), password=SHADOW_PW)
    crit = kp.add_group(kp.root_group, "Critical")
    sub = kp.add_group(crit, "Mail")
    other = kp.add_group(kp.root_group, "Finance")

    cf = kp.add_entry(crit, "Cloudflare", "me@example.com", SECRETS["cf_pw"],
                      url="https://dash.cloudflare.com", tags=["ICE"],
                      otp=f"otpauth://totp/cf?secret={SECRETS['cf_otp_seed']}")
    cf.set_custom_property("Recovery codes", SECRETS["cf_codes"], protect=True)
    cf.add_attachment(kp.add_binary(ATT_CF), "cf-codes.bin")

    kp.add_entry(sub, "Recovery Gmail", "rec@example.com", SECRETS["gmail_pw"],
                 notes=SECRETS["gmail_note"], tags=["Mail", "ice"])

    apple = kp.add_entry(crit, "Apple ID", "me@example.com", SECRETS["apple_pw"],
                         tags=["Apple", "ICE"])
    apple.add_attachment(kp.add_binary(ATT_APPLE), "recovery.txt")
    apple.add_attachment(kp.add_binary(b"\x00\xff" * 10), "tiny.bin")

    bank = kp.add_entry(other, "Bank", "acct", SECRETS["bank_pw"],
                        tags=["Finance"])
    bank.add_attachment(kp.add_binary(ATT_BANK), "statement.txt")

    gone = kp.add_entry(crit, "Old thing", "x", SECRETS["bin_pw"], tags=["ICE"])
    kp.trash_entry(gone)
    kp.save()
    return {"Cloudflare", "Recovery Gmail", "Apple ID"}


def untag(path, title):
    kp = PyKeePass(str(path), password=SHADOW_PW)
    e = kp.find_entries(title=title, first=True)
    e.tags = [t for t in e.tags if t.casefold() != "ice"]
    kp.save()


def run(args, stdin, env):
    r = subprocess.run([str(SCRIPT), *args], input=stdin, text=True,
                       capture_output=True, env=env)
    print("  $ ice-update " + " ".join(args) + f"   (exit {r.returncode})")
    for line in (r.stdout + r.stderr).splitlines():
        print("  | " + line)
    return r


def main():
    with tempfile.TemporaryDirectory(prefix="ice-test-") as t:
        tmp = Path(t)
        drive = tmp / "My Drive"
        cfg = drive / "mission-control/_config/ice-update/config.toml"
        cfg.parent.mkdir(parents=True)
        (drive / "crypts/ice").mkdir(parents=True)
        (tmp / "icloud/ICE").mkdir(parents=True)
        state = tmp / "state"
        cfg.write_text(f'''
shadow = "crypts/crypt-shadow.kdbx"
target_seconds = 0.2
[[destination]]
name = "Drive"
path = "crypts/ice/ice.kdbx"
[[destination]]
name = "iCloud"
path = "{tmp}/icloud/ICE/ice.kdbx"
[[destination]]
name = "go-bag USB"
path = "/Volumes/ICE-TEST-NOT-MOUNTED/ice.kdbx"
manual = ["copy ice.kdbx to the partner's phone"]
''')
        shadow = drive / "crypts/crypt-shadow.kdbx"
        tagged = make_shadow(shadow)
        ice_drive = drive / "crypts/ice/ice.kdbx"
        ice_cloud = tmp / "icloud/ICE/ice.kdbx"

        env = {**os.environ, "ICE_UPDATE_CONFIG": str(cfg),
               "XDG_STATE_HOME": str(state), "TMPDIR": str(tmp)}
        base = ["--no-yubikey", "--passwords-stdin"]

        print("\n1. dry run")
        r = run(base, SHADOW_PW + "\n", env)
        check(r.returncode == 0, "dry run exits 0")
        for title in tagged:
            check(title in r.stdout, f"dry run lists {title}")
        check("Bank" not in r.stdout, "dry run leaves out the untagged entry")
        check("Old thing" not in r.stdout, "dry run skips the recycle bin")
        check("pending, volume /Volumes/ICE-TEST-NOT-MOUNTED not mounted"
              in r.stdout, "unmounted USB listed as pending")
        check(not ice_drive.exists() and not ice_cloud.exists(),
              "dry run writes no vault")
        check(not state.exists(), "dry run writes no run record")

        print("\n2. first --apply, passphrase confirm mismatch")
        r = run(base + ["--apply"], f"{SHADOW_PW}\n{ICE_PP}\n{ICE_PP}x\n", env)
        check(r.returncode == 1 and not ice_drive.exists(),
              "mismatched confirmation writes nothing")

        print("\n3. first --apply")
        r = run(base + ["--apply"], f"{SHADOW_PW}\n{ICE_PP}\n{ICE_PP}\n", env)
        check(r.returncode == 0, "apply exits 0")
        check(ice_drive.is_file() and ice_cloud.is_file(),
              "both reachable copies written")
        check(ice_drive.read_bytes() == ice_cloud.read_bytes(),
              "copies are identical")

        kp = PyKeePass(str(ice_drive), password=ICE_PP)
        src = PyKeePass(str(shadow), password=SHADOW_PW)
        titles = {e.title for e in kp.entries}
        check(titles == tagged, f"ICE holds exactly the tagged entries {sorted(titles)}")
        kdf = kp.kdbx.header.value.dynamic_header.kdf_parameters.data.dict
        check(kp.version == (4, 0) and kdf["$UUID"].value == ARGON2ID
              and kdf["M"].value == 256 * 2**20, "KDBX4, Argon2id, 256 MiB")
        for e in kp.entries:
            s = src.find_entries(uuid=e.uuid, first=True)
            check(s is not None and s.title == e.title, f"{e.title}: UUID kept")
            check(e.password == s.password and e.username == s.username
                  and e.notes == s.notes and e.otp == s.otp
                  and e.custom_properties == s.custom_properties,
                  f"{e.title}: fields, notes, custom fields, TOTP identical")
            check(e.group.path == s.group.path, f"{e.title}: group path kept")
            a = {x.filename: x.data for x in e.attachments}
            b = {x.filename: x.data for x in s.attachments}
            check(a == b, f"{e.title}: {len(a)} attachments byte-identical")

        ledgers = sorted((state / "ice-update").glob("run-*.json"))
        check(len(ledgers) == 1, "one run record")
        rec = json.loads(ledgers[0].read_text())
        check(rec["sha256"] == hashlib.sha256(ice_drive.read_bytes()).hexdigest(),
              "run record sha256 matches the vault")
        check(rec["entry_count"] == 3 and rec["attachment_count"] == 3,
              "run record counts 3 entries, 3 attachments")
        check([d["status"] for d in rec["destinations"]][:2] == ["written"] * 2
              and rec["destinations"][2]["status"].startswith("pending"),
              "run record lists written and pending destinations")
        check(oct(ledgers[0].stat().st_mode & 0o777) == "0o600",
              "run record is private (0600)")

        print("\n4. --apply with the wrong passphrase")
        before = ice_drive.read_bytes()
        r = run(base + ["--apply"], f"{SHADOW_PW}\nwrong words here\n", env)
        check(r.returncode == 1 and ice_drive.read_bytes() == before,
              "wrong passphrase is refused, nothing replaced")

        print("\n5. untag Apple ID, --apply again")
        untag(shadow, "Apple ID")
        r = run(base + ["--apply"], f"{SHADOW_PW}\n{ICE_PP}\n", env)
        check(r.returncode == 0, "second apply exits 0")
        check({e.title for e in PyKeePass(str(ice_drive), password=ICE_PP).entries}
              == tagged - {"Apple ID"}, "rebuild drops the untagged entry")
        prev = ice_drive.with_name("ice.kdbx.prev")
        check(prev.is_file() and prev.read_bytes() == before,
              "previous vault kept as ice.kdbx.prev")
        check("Removed since last run: Apple ID" in r.stdout,
              "run reports what was removed")

        print("\n6. nothing plaintext left behind")
        needles = [v.encode() for v in SECRETS.values()]
        needles += [ATT_CF[:64], ATT_APPLE, ATT_BANK, ICE_PP.encode(),
                    SHADOW_PW.encode()]
        leaks, strays = [], []
        for f in tmp.rglob("*"):
            if not f.is_file():
                continue
            if ".tmp" in f.name:
                strays.append(f.name)
            data = f.read_bytes()
            leaks += [f.name for n in needles if n in data]
        strays += [d.name for d in tmp.rglob("ice-update-*") if d.is_dir()]
        check(not strays, f"no temp files or pipe folders left {strays}")
        check(not leaks, f"no plaintext secret in any file {sorted(set(leaks))}")
        names = sorted(str(f.relative_to(tmp)) for f in tmp.rglob("*") if f.is_file())
        print("  files left: " + ", ".join(names))

    print(f"\n{'FAILED' if failures else 'PASSED'}: "
          f"{len(failures)} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
