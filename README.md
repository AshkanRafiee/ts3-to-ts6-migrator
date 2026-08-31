# TeamSpeak 3 → TeamSpeak 6 Server Database Migrator

A self-contained Python tool that migrates the **channel structure, server
groups, and permission definitions** from a TeamSpeak 3 server database
(`ts3server.sqlitedb`) into a TeamSpeak 6 server database
(`tsserver.sqlitedb`).

It uses only Python's standard library (`sqlite3`). **No dependencies, no
uploads, everything runs locally.** Your databases never leave your machine.

> This is an independent, unofficial tool. It is **not** an official product
> of, nor affiliated with, TeamSpeak Systems GmbH. Use entirely at your own
> risk — see the [liability notice](#liability--warranty) and
> [trademark notice](#trademark) at the end of this readme.

---

## What it migrates

| Item | Details |
|------|---------|
| Channels | Structure (parent links) + all channel properties |
| Channel unique IDs | Regenerated with fresh UUIDs (required for TS6) |
| Channel permissions | Per-channel join/talk/delete power, etc. |
| Server groups | Custom groups, created as "Normal" groups with TS6 base perms |
| Group icons | `i_icon_id` carried over from TS3 |
| Normal group | TS3 permissions missing from the TS6 Normal group are added |
| Guest group | Default TS6 guest permissions are restricted to TS3-like behavior |
| Channel group perms | `perm_channel_groups` entries added if not already present |
| Server properties | Name + welcome message |
| Privilege key | Removed by default (`--keep-token` to keep it) |

**What it cannot migrate:**
- **Client identities (myTeamSpeak IDs)** — users must reconnect to the TS6
  server.
- **Icon image files** — copy your `icons/` directory manually.
- **Bans, client data, messages, tokens** — not part of this migration.

---

## Requirements

- **Python 3.8+** (only the standard library)
- Stop your **TS6 server** before migrating
- A **backup** of both database files

---

## Quick start

```bash
# Linux / macOS
python3 migrate.py /path/to/ts3server.sqlitedb /path/to/tsserver.sqlitedb

# Windows
python migrate.py .\ts3server.sqlitedb .\tsserver.sqlitedb
```

The tool writes the result to `tsserver.migrated.sqlitedb` in your current
directory. **Your original TS6 file is never modified.**

### Full workflow

1. **Stop** your TS6 server.
2. **Back up** both databases (and any `tsserver.sqlitedb-wal` /
   `tsserver.sqlitedb-shm` files).
3. Run the script with the paths to the TS3 and TS6 server databases.
4. If prompted (multi-server databases), choose the virtual server IDs to
   migrate.
5. Review the log, then **replace** `tsserver.sqlitedb` with the output file.
6. **Start** the TS6 server and verify everything came across.

---

## Options

```
usage: migrate.py ts3server.sqlitedb tsserver.sqlitedb [options]

positional arguments:
  ts3                   path to ts3server.sqlitedb
  ts6                   path to tsserver.sqlitedb

options:
  --out FILE            output file (default: tsserver.migrated.sqlitedb)
  --server3 ID          TS3 virtual server id (auto-detected when single)
  --server6 ID          TS6 virtual server id (auto-detected when single)
  --no-channel-perms    do not copy channel permissions
  --no-channel-groups   do not copy channel group permissions
  --no-server-props     do not copy server name / welcome message
  --keep-token          keep the TS6 privilege key (default is to remove it)
  -h, --help            show this help message and exit
```

Example with a custom output and preserving the privilege key:

```bash
python3 migrate.py ts3server.sqlitedb tsserver.sqlitedb --out backup/out.sqlitedb --keep-token
```

---

## Troubleshooting & guides

- **[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)** — common errors, empty
  databases, "readonly database" failures, and file-permission fixes (including
  Linux container setups with `chown`/`chmod`).
- **[docs/GUIDE.md](docs/GUIDE.md)** — a full step-by-step migration walkthrough
  and what to verify after the move.

---

## Liability & warranty

This software is provided **"as is"**, without warranty of any kind, express or
implied, including but not limited to the warranties of merchantability,
fitness for a particular purpose, and noninfringement. In no event shall the
authors or copyright holders be liable for any claim, damages, or other
liability — including data loss or server misconfiguration — arising from,
out of, or in connection with the software or its use.

**You are responsible for backing up your data before migrating.**

---

## Trademark

"TeamSpeak" and the TeamSpeak logo are trademarks of TeamSpeak Systems GmbH.
This project is an independent, unofficial tool and is **not affiliated with,
endorsed by, or sponsored by** TeamSpeak Systems GmbH. The "TeamSpeak" names
are used here only descriptively to indicate which software the tool
interoperates with. No TeamSpeak code, binaries, logos, or assets are
included in this repository.

---

## License

This project is licensed under the **GNU General Public License v3.0**
(GPL-3.0). See the [LICENSE](LICENSE) file for the full text.

Copyright (c) 2026 Ashkan Rafiee
