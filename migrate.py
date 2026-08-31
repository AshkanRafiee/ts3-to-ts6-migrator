#!/usr/bin/env python3
"""
TeamSpeak 3 -> TeamSpeak 6 Server Database Migrator

A tool for migrating channels, server groups, and permission definitions
from a TeamSpeak 3 server database (ts3server.sqlitedb) into a TeamSpeak 6
server database (tsserver.sqlitedb).

Copyright (C) 2026 Ashkan Rafiee

This file is part of the TS3 to TS6 Server Database Migrator.

This program is free software: you can redistribute it and/or modify it
under the terms of the GNU General Public License as published by the Free
Software Foundation, either version 3 of the License, or (at your option)
any later version.

This program is distributed in the hope that it will be useful, but WITHOUT
ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for
more details.

You should have received a copy of the GNU General Public License along
with this program. If not, see <https://www.gnu.org/licenses/>.

"TeamSpeak" is a trademark of TeamSpeak Systems GmbH. This tool is an
independent, unofficial project and is not affiliated with, endorsed by, or
sponsored by TeamSpeak Systems GmbH. No TeamSpeak code, binaries, logos, or
assets are included or distributed.

IMPORTANT
---------
* The TS6 server MUST be stopped before running this tool.
* ALWAYS keep a backup of both database files first.
* Client identities (myTeamSpeak IDs) CANNOT be migrated; users must reconnect.
* The tool writes to a NEW copy of the TS6 database; the original file is
  never modified. Review the output, then replace tsserver.sqlitedb with it.

Usage:
    python3 migrate.py /path/to/ts3server.sqlitedb /path/to/tsserver.sqlitedb [options]

Options:
    --out FILE          output file (default: tsserver.migrated.sqlitedb)
    --server3 ID        TS3 virtual server id (auto-detected when single)
    --server6 ID        TS6 virtual server id (auto-detected when single)
    --no-channel-perms  do not copy channel permissions
    --no-channel-groups do not copy channel group permissions
    --no-server-props   do not copy server name / welcome message
    --keep-token        keep the TS6 privilege key (default is to remove it)
"""

import argparse
import os
import sqlite3
import sys
import uuid

REQUIRED_TABLES = [
    "channels", "channel_properties", "groups_server", "perm_server_group",
    "servers", "server_properties", "perm_channel", "perm_channel_groups",
]

PERM_COLS = ["id1", "id2", "perm_id", "perm_value", "perm_negated", "perm_skip"]

# Permissions that are restricted (blocked) in the TS6 Guest group.
GUEST_RESTRICTS = [
    "b_channel_join_permanent",
    "b_channel_join_semi_permanent",
    "b_channel_join_temporary",
    "b_channel_create_temporary",
    "b_channel_create_modify_with_codec_opusvoice",
    "b_channel_create_with_maxclients",
    "b_channel_create_with_needed_talk_power",
    "b_channel_create_with_password",
    "b_channel_create_with_topic",
    "b_virtualserver_token_use",
]


class MigrationError(Exception):
    pass


def query(db, sql, params=()):
    try:
        return db.execute(sql, params).fetchall()
    except sqlite3.Error:
        return []


def detect_server_id(db, label):
    rows = query(db, "SELECT server_id, server_port FROM servers ORDER BY server_id")
    if not rows:
        return 1
    if len(rows) == 1:
        return rows[0][0]
    print(f"  [{label}] contains {len(rows)} virtual servers:")
    for sid, port in rows:
        print(f"      ID {sid} (Port {port})")
    chosen = input(f"  Which {label} server ID should be migrated "
                   f"(default {rows[0][0]}): ").strip()
    return int(chosen) if chosen else rows[0][0]


def open_readonly(path):
    if not os.path.isfile(path):
        raise MigrationError(f"File not found: {path}")
    with open(path, "rb") as fh:
        header = fh.read(16)
    if header != b"SQLite format 3\x00":
        raise MigrationError(f"Not a SQLite database: {path}")
    db = sqlite3.connect(path)
    try:
        tables = {r[0] for r in query(
            db, "SELECT name FROM sqlite_master WHERE type='table'")}
    except sqlite3.Error as exc:
        db.close()
        raise MigrationError(f"Could not read database {path}: {exc}")
    missing = [t for t in REQUIRED_TABLES if t not in tables]
    if missing:
        db.close()
        raise MigrationError(
            f"Not a TeamSpeak server database — missing tables: "
            f"{', '.join(missing)}. "
            f"Ensure the file is an initialized server DB and that the "
            f"server has been stopped.")
    db.close()
    return path


def check_ts6_server(db, sid):
    if not query(db, "SELECT server_id FROM servers WHERE server_id=?", (sid,)):
        raise MigrationError(
            f"Server ID {sid} does not exist in the TS6 database.")


def main():
    ap = argparse.ArgumentParser(description="TS3 -> TS6 server DB migration")
    ap.add_argument("ts3", help="path to ts3server.sqlitedb")
    ap.add_argument("ts6", help="path to tsserver.sqlitedb")
    ap.add_argument("--out", default="tsserver.migrated.sqlitedb")
    ap.add_argument("--server3", type=int, default=None)
    ap.add_argument("--server6", type=int, default=None)
    ap.add_argument("--no-channel-perms", action="store_true")
    ap.add_argument("--no-channel-groups", action="store_true")
    ap.add_argument("--no-server-props", action="store_true")
    ap.add_argument("--keep-token", action="store_true")
    args = ap.parse_args()

    print("=== TS3 -> TS6 Migration ===")
    print(f"TS3 db: {args.ts3}")
    print(f"TS6 db: {args.ts6}")

    print("\nValidating databases...")
    open_readonly(args.ts3)
    open_readonly(args.ts6)
    ts3 = sqlite3.connect(f"file:{os.path.abspath(args.ts3)}?mode=ro",
                          uri=True)
    ts6 = sqlite3.connect(f"file:{os.path.abspath(args.ts6)}?mode=ro",
                          uri=True)

    ts3_sid = args.server3 if args.server3 is not None \
        else detect_server_id(ts3, "TS3")
    ts6_sid = args.server6 if args.server6 is not None \
        else detect_server_id(ts6, "TS6")
    print(f"\nTS3 Server-ID: {ts3_sid} | TS6 Server-ID: {ts6_sid}")
    check_ts6_server(ts6, ts6_sid)

    ac = query(ts6, "SELECT COUNT(*) FROM perm_server_group "
                    "WHERE server_id=? AND id1=6", (ts6_sid,))
    if ac and ac[0][0] < 100:
        print("Warning: TS6 Server Admin group has only "
              f"{ac[0][0]} permissions (400+ expected).")

    print("Creating a writable copy of the TS6 database...")
    migrated = sqlite3.connect(args.out)
    ts6.backup(migrated)

    stats = {"channels": 0, "props": 0, "cperms": 0,
             "groups": 0, "gperms": 0, "cgperms": 0}

    # -------- Channels -----------------------------------------------------
    all_ch = query(ts3, "SELECT channel_id, channel_parent_id FROM channels "
                        "WHERE server_id=?", (ts3_sid,))
    sel = {ch[0] for ch in all_ch}
    for ch in all_ch:  # include missing parents of selected channels
        if ch[0] in sel and ch[1] > 0:
            sel.add(ch[1])

    if sel:
        print(f"\nMigrating {len(sel)} channels...")
        migrated.execute("DELETE FROM channel_properties "
                         "WHERE server_id=?", (ts6_sid,))
        migrated.execute("DELETE FROM channels WHERE server_id=?", (ts6_sid,))
        for chid, parent in all_ch:
            if chid not in sel:
                continue
            migrated.execute(
                "INSERT INTO channels (channel_id,channel_parent_id,"
                "server_id,org_channel_id) VALUES (?,?,?,NULL)",
                (chid, parent, ts6_sid))
            stats["channels"] += 1

        props = query(ts3, "SELECT id,ident,value FROM channel_properties "
                           "WHERE server_id=?", (ts3_sid,))
        for pid, ident, val in props:
            if pid not in sel:
                continue
            if ident == "channel_unique_identifier":
                val = str(uuid.uuid4())
            migrated.execute(
                "INSERT INTO channel_properties (server_id,id,ident,value) "
                "VALUES (?,?,?,?)", (ts6_sid, pid, ident, val))
            stats["props"] += 1

        try:
            migrated.execute("UPDATE sqlite_sequence SET seq=? "
                             "WHERE name='channels'", (max(sel),))
        except sqlite3.Error:
            pass

        has_default = query(migrated,
            "SELECT COUNT(*) FROM channel_properties WHERE server_id=? AND "
            "ident='channel_flag_default' AND value='1'", (ts6_sid,))
        if (not has_default or has_default[0][0] == 0) and stats["channels"] > 0:
            migrated.execute(
                "UPDATE channel_properties SET value='1' "
                "WHERE server_id=? AND id=? AND ident='channel_flag_default'",
                (ts6_sid, min(sel)))
        print(f"  {stats['channels']} channels with {stats['props']} "
              f"properties migrated")

    # -------- Channel permissions -------------------------------------------
    if not args.no_channel_perms and sel:
        print("\nMigrating channel permissions...")
        migrated.execute("DELETE FROM perm_channel WHERE server_id=?",
                         (ts6_sid,))
        for row in query(ts3, "SELECT " + ",".join(PERM_COLS) +
                         " FROM perm_channel WHERE server_id=?",
                         (ts3_sid,)):
            if row[0] not in sel:
                continue
            migrated.execute(
                "INSERT INTO perm_channel (server_id,id1,id2,perm_id,"
                "perm_value,perm_negated,perm_skip) VALUES "
                "(?,?,?,?,?,?,?)",
                (ts6_sid,) + tuple(row))
            stats["cperms"] += 1
        print(f"  {stats['cperms']} channel permissions migrated")

    # -------- Custom server groups -------------------------------------------
    std_groups = {r[0] for r in query(ts3,
        "SELECT group_id FROM groups_server WHERE server_id=? AND "
        "org_group_id IS NOT NULL AND org_group_id!=''", (ts3_sid,))}
    groups = [g for g in query(ts3,
        "SELECT g.group_id,g.name FROM groups_server g WHERE "
        "g.server_id=? ORDER BY g.group_id",
        (ts3_sid,))
        if g[0] > 8 or (g[0] <= 8 and g[0] not in std_groups)]

    if groups:
        print(f"\nMigrating {len(groups)} server groups...")
        ts6_normal = query(migrated,
            "SELECT perm_id,perm_value,perm_negated,perm_skip "
            "FROM perm_server_group WHERE server_id=? AND id1=7", (ts6_sid,))
        icons = {}
        for r in query(ts3,
            "SELECT id1,perm_value FROM perm_server_group WHERE server_id=? "
            "AND perm_id='i_icon_id' AND id1 NOT IN (6,7,8)", (ts3_sid,)):
            icons[r[0]] = r[1]

        for gid, name in groups:
            migrated.execute("DELETE FROM perm_server_group "
                             "WHERE server_id=? AND id1=?", (ts6_sid, gid))
            migrated.execute("DELETE FROM groups_server "
                             "WHERE server_id=? AND group_id=?",
                             (ts6_sid, gid))
            migrated.execute(
                "INSERT INTO groups_server (group_id,server_id,name,type,"
                "org_group_id) VALUES (?,?,?,1,NULL)",
                (gid, ts6_sid, name))
            for npid, nval, nneg, nskip in ts6_normal:
                migrated.execute(
                    "INSERT INTO perm_server_group (server_id,id1,id2,"
                    "perm_id,perm_value,perm_negated,perm_skip) "
                    "VALUES (?,?,0,?,?,?,?)",
                    (ts6_sid, gid, npid, nval, nneg, nskip))
            if gid in icons:
                migrated.execute(
                    "INSERT INTO perm_server_group (server_id,id1,id2,"
                    "perm_id,perm_value,perm_negated,perm_skip) "
                    "VALUES (?,?,0,'i_icon_id',?,0,0)",
                    (ts6_sid, gid, icons[gid]))
                stats["gperms"] += 1
            stats["groups"] += 1
            stats["gperms"] += len(ts6_normal)
            print(f"    {name} (ID:{gid}): {len(ts6_normal)} Perms"
                  + (" + Icon" if gid in icons else ""))
        print(f"  {stats['groups']} server groups created")

    # -------- Enhance Normal group (id1=7) ------------------------------------
    ts6_normal_set = {r[0] for r in query(migrated,
        "SELECT perm_id FROM perm_server_group WHERE server_id=? AND id1=7",
        (ts6_sid,))}
    ts3_normal = query(ts3, "SELECT perm_id,perm_value,perm_negated,perm_skip "
                            "FROM perm_server_group WHERE server_id=? AND "
                            "id1=7 ORDER BY perm_id", (ts3_sid,))
    add = [p for p in ts3_normal if p[0] not in ts6_normal_set]
    if add:
        print("\nEnhancing Normal group...")
        for perm, val, neg, skip in add:
            migrated.execute(
                "INSERT INTO perm_server_group (server_id,id1,id2,perm_id,"
                "perm_value,perm_negated,perm_skip) VALUES (?,7,0,?,?,?,?)",
                (ts6_sid, perm, val, neg, skip))
        print(f"  {len(add)} permissions added to Normal group")
    else:
        print("\nEnhancing Normal group: nothing to add.")

    # -------- Restrict Guest group (id1=8) ------------------------------------
    print("\nRestricting Guest group...")
    restricted = 0
    for perm in GUEST_RESTRICTS:
        exists = query(migrated, "SELECT COUNT(*) FROM perm_server_group "
                                 "WHERE server_id=? AND id1=8 AND perm_id=?",
                                 (ts6_sid, perm))
        if exists and exists[0][0]:
            migrated.execute("UPDATE perm_server_group SET perm_value=0 "
                             "WHERE server_id=? AND id1=8 AND perm_id=?",
                             (ts6_sid, perm))
        else:
            migrated.execute("INSERT INTO perm_server_group (server_id,id1,"
                             "id2,perm_id,perm_value,perm_negated,perm_skip) "
                             "VALUES (?,8,0,?,0,0,0)", (ts6_sid, perm))
        restricted += 1
    has_join_power = query(migrated, "SELECT COUNT(*) FROM perm_server_group "
                                     "WHERE server_id=? AND id1=8 AND "
                                     "perm_id='i_channel_join_power'",
                                     (ts6_sid,))
    if not has_join_power or has_join_power[0][0] == 0:
        migrated.execute("INSERT INTO perm_server_group (server_id,id1,id2,"
                         "perm_id,perm_value,perm_negated,perm_skip) "
                         "VALUES (?,8,0,'i_channel_join_power',1,0,0)",
                         (ts6_sid,))
        migrated.execute("INSERT INTO perm_server_group (server_id,id1,id2,"
                         "perm_id,perm_value,perm_negated,perm_skip) "
                         "VALUES (?,8,0,'i_channel_needed_join_power',1,0,0)",
                         (ts6_sid,))
    print(f"  {restricted} guest permissions restricted")

    # -------- Channel group permissions ----------------------------------------
    if not args.no_channel_groups:
        print("\nAdding channel group permissions...")
        existing = {r[0] for r in query(migrated,
            "SELECT id1||'|'||perm_id FROM perm_channel_groups "
            "WHERE server_id=" + str(ts6_sid))}
        for row in query(ts3, "SELECT id1,id2,perm_id,perm_value,perm_negated,"
                              "perm_skip FROM perm_channel_groups WHERE "
                              "server_id=" + str(ts3_sid)):
            if (str(row[0]) + "|" + row[2]) in existing:
                continue
            migrated.execute(
                "INSERT INTO perm_channel_groups (server_id,id1,id2,perm_id,"
                "perm_value,perm_negated,perm_skip) VALUES "
                "(?,?,?,?,?,?,?)",
                (ts6_sid,) + tuple(row))
            stats["cgperms"] += 1
        print(f"  {stats['cgperms']} channel group permissions added")

    # -------- Server properties -----------------------------------------------
    if not args.no_server_props:
        print("\nMigrating server properties...")
        for prop in ["virtualserver_name", "virtualserver_welcomemessage"]:
            val = query(ts3, "SELECT value FROM server_properties WHERE "
                             "server_id=? AND ident=?", (ts3_sid, prop))
            if val and val[0][0]:
                migrated.execute("UPDATE server_properties SET value=? "
                                 "WHERE server_id=? AND ident=?",
                                 (val[0][0], ts6_sid, prop))
                print(f"    {prop} = \"{val[0][0]}\"")
        print("  Server properties transferred")

    # -------- Privilege key -----------------------------------------------------
    if not args.keep_token:
        print("\nRemoving privilege key...")
        migrated.execute("DELETE FROM tokens WHERE server_id=?", (ts6_sid,))
        migrated.execute("UPDATE server_properties SET value='' "
                         "WHERE server_id=? AND "
                         "ident='virtualserver_autogenerated_privilegekey'",
                         (ts6_sid,))
        print("  Privilege key removed")

    migrated.commit()
    migrated.close()
    ts3.close()
    ts6.close()

    print("\n=== Migration completed successfully ===")
    print("Channels: {ch}  Ch-Perms: {cp}  Groups: {gr}  "
          "Group-Perms: {gp}  Ch-Grp-Perms: {cg}".format(
              ch=stats["channels"], cp=stats["cperms"], gr=stats["groups"],
              gp=stats["gperms"], cg=stats["cgperms"]))
    print(f"\nOutput written to: {os.path.abspath(args.out)}")
    print("Stop your TS6 server, back up, replace tsserver.sqlitedb with the "
          "output file, then start the server. Client identities (myTeamSpeak) "
          "must reconnect.")


if __name__ == "__main__":
    try:
        main()
    except MigrationError as exc:
        print(f"\nError: {exc}", file=sys.stderr)
        sys.exit(1)
