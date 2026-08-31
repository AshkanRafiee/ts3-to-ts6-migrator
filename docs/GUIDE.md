# Migration Guide

A step-by-step walkthrough for moving from a TeamSpeak 3 server to a
TeamSpeak 6 server using this tool.

> This tool is an independent, unofficial project and is **not affiliated
> with or endorsed by** TeamSpeak Systems GmbH. "TeamSpeak" is a trademark of
> TeamSpeak Systems GmbH, used here only descriptively. Use at your own risk
> and always back up your data.

---

## What you need

- The **TS3 server database** — `ts3server.sqlitedb`
- The **TS6 server database** — `tsserver.sqlitedb`
- Python 3.8+
- Shell access to the machine(s) hosting your servers

---

## Step 1 — Back up everything

Before touching anything, make a full copy of both databases **and** their
WAL/SHM sidecar files if present:

```bash
cp ts3server.sqlitedb ts3server.sqlitedb.bak
cp tsserver.sqlitedb tsserver.sqlitedb.bak        # TS6
cp tsserver.sqlitedb-wal /tmp/ 2>/dev/null        # if present
cp tsserver.sqlitedb-shm /tmp/ 2>/dev/null        # if present
```

Never skip the backup. If anything goes wrong you must be able to restore.

---

## Step 2 — Initialize and stop the TS6 server

The TS6 server must have a **valid, initialized** database. If `tsserver.sqlitedb`
does not exist yet or is empty (a few KB, no tables):

1. Start the TS6 server once.
2. Let it fully boot so it creates the standard schema and a default virtual
   server.
3. Confirm the console shows no `readonly database` or schema errors.
4. **Stop the server.**

The destination database must be **stopped and not in use** while you migrate.

---

## Step 3 — Run the migration

Place both databases (or their paths) where the script can reach them, then:

```bash
# Linux / macOS
python3 migrate.py /path/to/ts3server.sqlitedb /path/to/tsserver.sqlitedb

# Windows
python migrate.py .\ts3server.sqlitedb .\tsserver.sqlitedb
```

If either database holds **more than one virtual server**, you will be prompted
to choose the server IDs to migrate. For single-server databases the ID is
auto-detected.

### Customize what is migrated

```bash
# Keep the TS6 privilege key instead of removing it
python3 migrate.py ts3server.sqlitedb tsserver.sqlitedb --keep-token

# Skip certain categories
python3 migrate.py ts3server.sqlitedb tsserver.sqlitedb \
    --no-channel-perms --no-channel-groups --no-server-props
```

All options are listed by running `python3 migrate.py --help`.

---

## Step 4 — Review the log

The script prints totals for:

- Channels migrated (and their properties)
- Channel permissions
- Server groups created (and their base permissions + icons)
- Normal-group enhancements
- Guest-group restrictions
- Channel-group permissions added

Read these numbers to confirm the migration did what you expected.

---

## Step 5 — Replace the TS6 database

The script writes `tsserver.migrated.sqlitedb` in the current directory. Your
original file is never modified. To apply the migration:

1. Keep the **server stopped**.
2. Remove any stale `tsserver.sqlitedb-wal` / `-shm` files.
3. Replace the file:

   ```bash
   mv tsserver.migrated.sqlitedb tsserver.sqlitedb
   ```

4. Copy your **icons** directory from the TS3 server to the TS6 server (icon
   files are not part of the database migration).

---

## Step 6 — Start and verify

1. Start the TS6 server.
2. Check the console/log for errors.
3. Confirm:
   - The **virtual server name** and **welcome message** are correct.
   - Your **channels** are present with the correct hierarchy.
   - Your **server groups** exist with the expected permissions.
   - **Guests** cannot do things they couldn't on TS3 (join everything, create
     channels, use the privilege key, etc.).
   - Non-default channel permissions are applied.

---

## After the migration

- **Users must reconnect.** Client identities (myTeamSpeak IDs) cannot be
  migrated. Ask users to reconnect; assign server groups to them again if
  needed.
- **Server Admins** keep the standard TS6 Server Admin group — those are not
  replaced by the migration.
- Keep your backups until you are fully satisfied the migration worked.

---

## Restoring if something goes wrong

Restore the original TS6 database:

```bash
cp tsserver.sqlitedb.bak tsserver.sqlitedb
rm -f tsserver.sqlitedb-wal tsserver.sqlitedb-shm
```

Restart the server. Your TS3 server is untouched throughout, so you always have
a working fallback.
