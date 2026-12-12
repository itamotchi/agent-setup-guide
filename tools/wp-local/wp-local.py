#!/usr/bin/env python3
"""wp-local: run a bounded set of WP-CLI commands against a Local site.

For agents working on sites of the Local app, Mac only. Installed on the
machine in a folder that is root's, with a link named wp-local on the
PATH (README.md beside this file): the allowed list is a fence, and an
installed copy is not edited -- the tool is changed in its master alone.

Usage:  wp-local <site> <command> [<args>...]

<site>     A Local site name as shown in Local (e.g. example.test), or its
           folder name. The site must be running in Local.
<command>  One of ALLOWED below; anything else is refused.

The WordPress install, PHP binary, php.ini and MySQL socket are resolved
from Local's own registry, so the caller never passes --path. WordPress
is loaded after wp-local-guard.php: external HTTP blocked, cron spawn
off, mail suppressed. Every run executes the site's WordPress, plugins
included, against its database -- an effect outside the workspace, even for
read-only commands.

db export and db import take a single SQL file under the caller's
working directory, made absolute (WP-CLI runs from the WordPress root,
so a relative path would resolve there, not in the workspace); stdin (-)
is refused. export passes only --tables through; import passes no
options, and its file is scanned for mysql client escape commands
(\\!, source, ...) so the import stays a data-only load rather than a
second code path. Both shell out to Local's own mysqldump / mysql,
resolved from the site's database build and prepended to PATH -- the
process PATH does not otherwise carry them.
"""

import glob
import json
import os
import platform
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
GUARD = os.path.join(HERE, "wp-local-guard.php")
LOCAL = os.path.expanduser("~/Library/Application Support/Local")
WPCLI = ("/Applications/Local.app/Contents/Resources/extraResources/"
         "bin/wp-cli/wp-cli.phar")

# command -> allowed subcommands (None: eval-file, which takes a file).
# A command is added only if its own reach is local and effect-bounded
# (no network / install / remote); db export/import additionally take a
# confined file, handled below. The table bounds the command surface,
# not capability -- eval-file already carries arbitrary PHP.
ALLOWED = {
    "eval-file": None,
    "rewrite": {"list", "flush"},
    "post-type": {"get", "list"},
    "taxonomy": {"get", "list"},
    "post": {"get", "list"},
    "term": {"get", "list"},
    "option": {"get"},
    "config": {"get"},
    "db": {"tables", "export", "import"},
}
# db subcommands that take a file argument confined to the caller's cwd.
DB_FILE_SUBS = {"export", "import"}
# Global parameters the caller may not pass: wp-local owns --path and
# --require; the rest reach remote hosts, run inline code or wait on stdin.
REFUSED_PARAMS = {"path", "require", "ssh", "http", "exec", "prompt"}
PROJECT_CONFIGS = ("wp-cli.local.yml", "wp-cli.yml")

# mysql client commands that reach outside the database -- a shell (\!,
# system), another file (\., source), a file or program (\T/tee,
# \P/pager, \e/edit). A mysqldump-produced dump never begins a line with
# one, so an import file that does is not a plain dump: refuse it. The
# short forms are case-sensitive; the long forms are the first word of a
# line, case-insensitive.
IMPORT_SHELL_SHORT = ("\\!", "\\.", "\\T", "\\P", "\\e")
IMPORT_SHELL_LONG = {"system", "source", "tee", "pager", "edit"}


def refuse(reason):
    sys.stderr.write(
        "wp-local: refused: %s\n"
        "Not permitted by wp-local's allowed list (in wp-local.py; a "
        "fence, not changed where the tool is installed). Treat this "
        "like a denied permission: do not retry or work around it; report "
        "to the user, in the user's language, the command, what it was "
        "for and this message, and stop. Additions are made in the "
        "tool's master alone.\n" % reason)
    sys.exit(2)


def fail(reason):
    sys.stderr.write("wp-local: error: %s\n" % reason)
    sys.exit(1)


def usage():
    lines = ["usage: wp-local <site> <command> [<args>...]",
             "allowed commands:"]
    for cmd, subs in ALLOWED.items():
        lines.append("  " + (cmd + " <file>" if subs is None
                             else cmd + " " + "|".join(sorted(subs))))
    sys.stderr.write("\n".join(lines) + "\n")
    sys.exit(2)


def confine_file(cwd, arg, must_exist, label):
    """Resolve arg to an absolute path strictly under cwd (WP-CLI runs
    from the WordPress root, so the path handed on must be absolute),
    refusing stdin and anything that escapes cwd. must_exist: the file
    must already be a regular file (import, eval-file); otherwise its
    parent directory must exist and any existing target be a plain file
    (export)."""
    if arg == "-":
        refuse("%s from stdin" % label)
    root = os.path.realpath(cwd)
    full = os.path.realpath(os.path.join(cwd, arg))
    if not full.startswith(root + os.sep):
        refuse("%s outside the current directory: %s" % (label, arg))
    if must_exist:
        if not os.path.isfile(full):
            fail("%s: no such file: %s" % (label, arg))
    else:
        if not os.path.isdir(os.path.dirname(full)):
            fail("%s: no such directory: %s" % (label,
                                                os.path.dirname(arg) or "."))
        if os.path.exists(full) and not os.path.isfile(full):
            fail("%s: not a regular file: %s" % (label, arg))
    return full


def scan_import(path):
    """Refuse an import file that is not a plain SQL dump, i.e. whose
    content would make the mysql client reach a shell, a file or a
    program. Checks the start of each line only -- the form these
    commands take in practice and the one a dump never produces."""
    try:
        f = open(path, encoding="utf-8", errors="replace")
    except OSError as e:
        fail("db import: cannot read %s: %s" % (path, e))
    with f:
        for n, line in enumerate(f, 1):
            s = line.lstrip()
            if not s:
                continue
            for tok in IMPORT_SHELL_SHORT:
                if s.startswith(tok):
                    refuse("db import: line %d is the mysql client command "
                           "'%s'; the file must be SQL only" % (n, tok))
            word = s.split(None, 1)[0].lower().rstrip(";")
            if word in IMPORT_SHELL_LONG:
                refuse("db import: line %d begins with the mysql client "
                       "command '%s'; the file must be SQL only" % (n, word))


def check_args(args, cwd):
    """Refuse anything outside ALLOWED; return (args, command, sub) with
    any confined file argument rewritten to an absolute path."""
    positional = []
    for i, a in enumerate(args):
        if a.startswith("--"):
            name = a[2:].split("=", 1)[0]
            if name in REFUSED_PARAMS:
                refuse("parameter --%s" % name)
        else:
            positional.append(i)
    if not positional:
        refuse("no command given")
    cmd = args[positional[0]]
    if cmd.startswith("@"):
        refuse("alias %s" % cmd)
    if cmd not in ALLOWED:
        refuse("command '%s'" % cmd)
    out = list(args)
    subs = ALLOWED[cmd]
    sub = None
    if subs is None:
        # eval-file: a single file argument, must already exist.
        if len(positional) < 2:
            refuse("eval-file without a file")
        i = positional[1]
        out[i] = confine_file(cwd, args[i], True, "eval-file")
    else:
        sub = args[positional[1]] if len(positional) > 1 else ""
        if sub not in subs:
            refuse("command '%s'" % ("%s %s" % (cmd, sub)).strip())
        if cmd == "db" and sub in DB_FILE_SUBS:
            # db export/import take one confined file. export may pass
            # only --tables (so no --result-file, --host, etc. slips
            # through to mysqldump); import passes no options at all.
            opt_allow = {"tables"} if sub == "export" else set()
            for a in args:
                if a.startswith("--"):
                    name = a[2:].split("=", 1)[0]
                    if name not in opt_allow:
                        refuse("db %s: option --%s" % (sub, name))
            files = [p for p in positional if p > positional[1]]
            if len(files) != 1:
                refuse("db %s needs exactly one file" % sub)
            i = files[0]
            out[i] = confine_file(cwd, args[i], sub == "import",
                                  "db %s" % sub)
            if sub == "import":
                scan_import(out[i])
    return out, cmd, sub


def find_site(key):
    try:
        with open(os.path.join(LOCAL, "sites.json"), encoding="utf-8") as f:
            sites = json.load(f)
    except (OSError, ValueError) as e:
        fail("cannot read Local's sites.json: %s" % e)
    hits = [(sid, s) for sid, s in sites.items() if s.get("name") == key]
    if not hits:
        hits = [(sid, s) for sid, s in sites.items()
                if os.path.basename(os.path.normpath(
                    os.path.expanduser(s.get("path") or "/"))) == key]
    if len(hits) != 1:
        fail("no single Local site named '%s' (sites: %s)" % (
            key, ", ".join(sorted(str(s.get("name")) for s in sites.values()))))
    return hits[0]


def build_number(path):
    m = re.search(r"\+(\d+)$", path)
    return int(m.group(1)) if m else -1


def find_php(ini, version):
    """The PHP build the site's php.ini was written for (its
    extension_dir); else the site's PHP version, native build first."""
    try:
        with open(ini, encoding="utf-8", errors="replace") as f:
            m = re.search(r'^\s*extension_dir\s*=\s*"?([^"\r\n]+)"?',
                          f.read(), re.M)
    except OSError:
        m = None
    if m:
        mm = re.match(r"(.*/lightning-services/[^/]+/bin/[^/]+)/",
                      m.group(1).strip())
        if mm:
            php = os.path.join(mm.group(1), "bin", "php")
            if os.access(php, os.X_OK):
                return php
    builds = sorted(glob.glob(os.path.join(
        glob.escape(os.path.join(LOCAL, "lightning-services")),
        "php-%s+*" % glob.escape(version))), key=build_number, reverse=True)
    plats = (["darwin-arm64", "darwin"] if platform.machine() == "arm64"
             else ["darwin"])
    for b in builds:
        for p in plats:
            php = os.path.join(b, "bin", p, "bin", "php")
            if os.access(php, os.X_OK):
                return php
    fail("no Local PHP %s binary found" % (version or "(unknown version)"))


def find_mysql_dir(site):
    """Directory holding this site's Local MySQL/MariaDB client binaries
    (both mysqldump and mysql). Prefer the build matching the site's
    declared database version; else the newest build that carries both
    clients. Mirrors find_php's lightning-services layout, with a
    recursive fallback for builds that nest the clients differently."""
    ls = os.path.join(LOCAL, "lightning-services")
    services = site.get("services") or {}
    wanted = []  # (engine, version), preferred order
    for key, svc in services.items():
        if not isinstance(svc, dict):
            continue
        ver = svc.get("version")
        if not ver:
            continue
        tag = (str(key) + " " + str(svc.get("name") or "")
               + " " + str(svc.get("type") or "")).lower()
        if "mariadb" in tag:
            wanted.append(("mariadb", str(ver)))
        elif "mysql" in tag or "database" in tag:
            wanted.append(("mysql", str(ver)))
    cand = []
    for engine, ver in wanted:
        cand += sorted(glob.glob(os.path.join(
            glob.escape(ls), "%s-%s+*" % (engine, glob.escape(ver)))),
            key=build_number, reverse=True)
    for engine in ("mysql", "mariadb"):
        cand += sorted(glob.glob(os.path.join(
            glob.escape(ls), "%s-*" % engine)), key=build_number,
            reverse=True)
    plats = (["darwin-arm64", "darwin"] if platform.machine() == "arm64"
             else ["darwin"])
    seen = set()
    for d in cand:
        if d in seen:
            continue
        seen.add(d)
        for p in plats:
            base = os.path.join(d, "bin", p, "bin")
            if (os.access(os.path.join(base, "mysqldump"), os.X_OK)
                    and os.access(os.path.join(base, "mysql"), os.X_OK)):
                return base
        for dump in glob.glob(os.path.join(
                glob.escape(d), "**", "mysqldump"), recursive=True):
            base = os.path.dirname(dump)
            if (os.access(dump, os.X_OK)
                    and os.access(os.path.join(base, "mysql"), os.X_OK)):
                return base
    fail("no Local mysqldump/mysql client found under %s; report to "
         "the user" % ls)


def find_wp_root(site_path):
    public = os.path.join(os.path.expanduser(site_path), "app", "public")
    if os.path.isfile(os.path.join(public, "wp-load.php")):
        return public
    subs = glob.glob(os.path.join(glob.escape(public), "*", "wp-load.php"))
    if len(subs) == 1:
        return os.path.dirname(subs[0])
    fail("cannot locate a single WordPress install under %s" % public)


def check_no_project_config(start):
    d = os.path.realpath(start)
    while True:
        for name in PROJECT_CONFIGS:
            p = os.path.join(d, name)
            if os.path.exists(p):
                fail("a WP-CLI project config applies here (%s); wp-local "
                     "does not run under one -- report to the user" % p)
        parent = os.path.dirname(d)
        if parent == d:
            return
        d = parent


def main(argv):
    if len(argv) < 2:
        usage()
    key = argv[0]
    args, command, sub = check_args(argv[1:], os.getcwd())
    sid, site = find_site(key)
    run = os.path.join(LOCAL, "run", sid)
    sock = os.path.join(run, "mysql", "mysqld.sock")
    ini = os.path.join(run, "conf", "php", "php.ini")
    if not os.path.exists(sock):
        fail("Local site '%s' is not running (no MySQL socket); "
             "it has to be started in Local" % key)
    if not os.path.isfile(ini):
        fail("no php.ini for '%s' at %s" % (key, ini))
    version = ((site.get("services") or {}).get("php") or {}).get("version", "")
    php = find_php(ini, version)
    wp_root = find_wp_root(site.get("path") or "")
    check_no_project_config(wp_root)
    for p, what in ((WPCLI, "Local's bundled WP-CLI"),
                    (GUARD, "the wp-local guard")):
        if not os.path.isfile(p):
            fail("%s not found at %s" % (what, p))
    env = dict(os.environ)
    env.update({
        "WP_CLI_CONFIG_PATH": os.devnull,     # no global config/aliases
        "WP_CLI_PACKAGES_DIR": "/var/empty",  # no installed packages
        "WP_CLI_DISABLE_AUTO_CHECK": "1",     # no update check
        "MYSQL_UNIX_PORT": sock,
    })
    # db export/import shell out to Local's mysqldump / mysql; the
    # process PATH does not include them, so prepend the site's build.
    if command == "db" and sub in DB_FILE_SUBS:
        env["PATH"] = find_mysql_dir(site) + os.pathsep + env.get("PATH", "")
    # OPcache off for this one-shot CLI run: it gains nothing from the
    # cache, and at startup OPcache creates a lock file in /tmp, which a
    # sandboxed session may not write (PHP then stops, exit 254).
    cmd_line = [php, "-c", ini,
                "-d", "opcache.enable_cli=0",
                "-d", "mysqli.default_socket=" + sock,
                "-d", "pdo_mysql.default_socket=" + sock,
                WPCLI, "--path=" + wp_root, "--require=" + GUARD] + args
    os.chdir(wp_root)
    os.execve(php, cmd_line, env)


if __name__ == "__main__":
    main(sys.argv[1:])
