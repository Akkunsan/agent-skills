# NOOB Future Plans — NOT IMPLEMENTED

Everything in this file is a plan, not a feature. Do not treat anything
here as implemented, and do not write SKILL.md or scripts that assume it
exists. When an item is built, move it out of this file and document it
in SKILL.md.

## User-to-user .noob exchange (transport / registry)

Status: NOT IMPLEMENTED.

- The NOOB Binary Standard v1, the verification protocol, and the
  hierarchical archive are implemented locally
  (`scripts/noob_binary.py`, `noob_protocol.py`, `noob_archive.py`),
  but there is no way for one NOOB user to send a `.noob` file to
  another: no registry, no server, no exchange endpoint, no
  upload/download path.
- The pool (`scripts/noob_pool.py`) shares reports via GitHub Issues
  and local JSON import only, and it cannot ingest `.noob` files.
- The three `.noob` scripts are not yet published in the public
  repository.
- Until a transport exists, `.noob` files move only by hand (copy the
  file yourself), and a hand-copied file must still pass protocol
  verification (TRUSTED verdict) before its contents are trusted.

## How to add a future idea

Put it here, not in SKILL.md. Each entry needs a one-line status
(NOT IMPLEMENTED, or a date and a link once it is built) and the
reason it is not part of the skill yet.
