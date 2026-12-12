# wp-local

`wp-local <site> <command> [<args>...]` runs one of a fixed set of
WP-CLI commands against a WordPress site of the Local app
(localwp.com) on a Mac. It is how an agent runs WP-CLI against a
Local site.

A Local site is often a copy of a production site, its plugins and
their credentials included, and WP-CLI can install code, reach remote
hosts and run commands that plugins register. So the bound is held in
the runner itself: an allowed list of commands, and a guard loaded
before WordPress — external requests through WordPress's HTTP API
blocked, cron not spawned, mail held back.

Mac only: the runner reads Local's folders under
`~/Library/Application Support/Local` and runs the WP-CLI inside
`/Applications/Local.app`. On another system it is not installed, and
that is intended.

This file is read in two places: in the repository that holds the
tool's master, by whoever installs it ("Installing"), and beside the
installed program, by an agent that uses it ("What holds in every
use", "Use", "The check").

## What holds in every use

- **A refusal is final.** `wp-local: refused: …` means a command, a
  parameter or a file is outside what the runner allows. Do not try
  it in another form, and do not reach the same end another way —
  `wp`, Local's PHP or `wp-cli.phar` by path, a database client, or
  an `eval-file` written to do what was just refused: the list is the
  fence, and a way around it undoes what it is for. Tell the user, in
  the user's language, the command, what it was for and the message,
  and stop: after a refusal the next step is the user's. (Hence the
  table under "Use" is looked at before a call.)
- **An installed copy is not edited.** The allowed list (`ALLOWED` in
  `wp-local.py`) is a fence against the agent that calls it, so the
  installed files belong to root and an agent working as the user
  cannot write them. The tool is changed in its master alone — the
  folder `tools/wp-local/` of the repository it came from,
  `https://github.com/itamotchi/agent-setup-guide` — and comes
  onto a machine by the user's own hand ("Installing"). If a command
  is missing from the list, or something here looks wrong, tell the
  user.
- **Every run executes the site's WordPress, plugins included,
  against its database, even for a read** — an effect outside the
  project's folder. The guard covers WordPress's HTTP API, cron and
  mail, and nothing else: PHP run through `eval-file` can do what PHP
  can. A file written for `eval-file` is therefore held to the
  guard's purpose by whoever writes it — nothing leaves the Mac,
  nothing is installed — and to what the task needs of the site.
- What a Local site is to a project — which sites there are, what
  their data is and whether it may be lost, whether a session may run
  `wp-local` without asking — is in the project's own files, not
  here; where they say nothing, ask the user. A project holds no copy of the tool: it says that its work
  needs `wp-local`, as it would of any program the machine has to
  have.

## Use

- `<site>` is the site's name as Local shows it, or its folder name.
  The site has to be running in Local, and the runner cannot start it
  (`wp-local: error: … is not running`): ask the user to start it.
- No `--path` is passed: the runner takes the site's folder from
  Local's registry and finds the PHP build, `php.ini` and the MySQL
  socket in Local's own folders.
- The allowed commands. `wp-local` with no arguments prints the list
  the runner holds, which is the one that counts (on stderr, exit 2:
  a usage message, not a refusal):

  | command | subcommands |
  |---|---|
  | `eval-file <file>` | |
  | `rewrite` | `list`, `flush` |
  | `post-type`, `taxonomy`, `post`, `term` | `get`, `list` |
  | `option` | `get` |
  | `config` | `get` |
  | `db` | `tables`, `export <file>`, `import <file>` |

  WP-CLI's own options for these pass through (`--format=json`,
  `--fields=…`). Refused: `--path`, `--require`, `--ssh`, `--http`,
  `--exec`, `--prompt`, and an alias (`@name`).
- Look at the table before calling. A read or a local change that no
  listed command makes is done with `eval-file`, which runs a PHP
  file inside the site. What the list leaves out on purpose —
  installing code, reaching another host — is not done through it
  either.
- The file of `eval-file`, `db export` and `db import` lies under the
  directory the command is called from; a path that leaves it, and
  stdin (`-`), are refused. That directory stands for the caller's
  workspace: call from the project's own directory, and do not change
  directory to bring another file within reach. (The check below is
  the one call made from the tool's own folder.)
  - `eval-file <file>`: the file exists.
  - `db export <file>`: one file; an existing one is overwritten. The
    only option that passes is `--tables=<a,b>`, written with `=`.
  - `db import <file>`: one existing file and no option. A file in
    which a line begins with a command of the mysql client (`\!`,
    `source`, `system`, `tee`, `pager`, `edit`) is refused. The scan
    sees the start of lines only: it checks a dump, and is no licence
    for a file made to pass it.
  - A dump holds the site's data, its users included; whether and
    where one may be kept is the project's to say.
- An error is not a refusal. `wp-local: error: …` (exit 1) says what
  is missing — among others a site name Local does not have (the
  message lists those it has), the site not running, a file not
  found, Local's PHP or database clients not found, a WP-CLI config
  file (`wp-cli.yml`, `wp-cli.local.yml`) at or above the WordPress
  root, under which the runner does not run. Mend it if it is the
  session's own (a name, a path); otherwise tell the user, and move
  or delete nothing to get past it.
- `wp-local: mail suppressed (to: …; subject: …)` on stderr: the site
  tried to send mail and the guard held it. Nothing was sent.
- `wp-local` not found: try `/usr/local/bin/wp-local` — a shell
  may lack `/usr/local/bin` on its `PATH`. If that is not there
  either, on a Mac it is not installed, and the user installs it
  ("Installing"); on another system it is not meant to be.
- Stopped by the agent's own sandbox — a file of Local's that cannot
  be read, the MySQL socket refused: "Under an agent's sandbox",
  below, lists what has to be open. Tell the user what was refused.

## Installing

The user installs it, in a terminal of their own: the steps ask for
the administrator's password, and that is the point of them. An agent
gives the user the commands and the folder to run them in, and does
not run them. The check afterwards needs no password: the agent runs
it, or the user.

**Where it goes**, the same on every Mac, so that a project's
programs and procedures can count on it:

- `/usr/local/lib/wp-local/` — the runner `wp-local.py`, the two PHP
  files that have to lie beside it, and this file; owned by root.
- `/usr/local/bin/wp-local` — a symbolic link to the runner.
  `/usr/local/bin` is on a Mac's standard `PATH` (`/etc/paths`), so
  the tool is called by name from any directory. The runner finds the
  guard beside its own real path, so it works through the link.

What root's ownership guards is the files: the allowed list and the
guard cannot be rewritten without the password. It does not guard the
name: a `wp-local`, or a `python3`, in a directory earlier on the
`PATH` that the user can write would run in its place, and keeping an
agent from writing there is its sandbox's part. And on a Mac where
`/usr/local/bin` and `/usr/local/lib` belong to the user — an Intel
Mac with Homebrew — the user, and so an agent working as the user,
can replace what lies in them: there the fence rests on the agent's
sandbox alone. The steps are the same there.

**It needs**: `python3` on the `PATH` (the runner uses the standard
library alone; `python3 --version` shows whether it is there — on a
Mac without one, Apple's Command Line Tools bring it, `xcode-select
--install`); Local in `/Applications`; the site running in Local.

**The steps.** Get this repository (a `git clone`, or the ZIP from
its page, unpacked anywhere), open a terminal in its folder
`tools/wp-local/`, and run:

```sh
sudo mkdir -p /usr/local/lib/wp-local /usr/local/bin
sudo cp wp-local.py wp-local-guard.php wp-local-selftest.php README.md /usr/local/lib/wp-local/
sudo chmod 755 /usr/local/lib/wp-local/wp-local.py
sudo chmod 644 /usr/local/lib/wp-local/wp-local-guard.php /usr/local/lib/wp-local/wp-local-selftest.php /usr/local/lib/wp-local/README.md
sudo xattr -dr com.apple.quarantine /usr/local/lib/wp-local
sudo ln -sf /usr/local/lib/wp-local/wp-local.py /usr/local/bin/wp-local
```

(The `xattr` line takes off the mark macOS puts on files that came
through a browser's download, which the copy carries along and which
can keep a script from running; after a `git clone` there is none,
and the line does nothing and prints nothing.)

Then `wp-local` with no arguments prints the allowed commands. If the
shell finds another `wp-local` first (`command -v wp-local` shows
which) — an earlier install, a file of the same name elsewhere on the
`PATH` — the user removes that one, or it goes on being the one that
runs.
If the name is not found at all, the shell at hand does not carry
`/usr/local/bin` on its `PATH` (an application started from the Dock
may not): there the tool is called as `/usr/local/bin/wp-local`.
Then run the check below.

**Under an agent's sandbox.** Where the agent's commands run in a
sandbox, a command has to be able to read `/usr/local/lib/wp-local`
and `/usr/local/bin/wp-local`, `/Applications/Local.app`, the site's
own folder (its path is in Local's `sites.json`) and, under
`~/Library/Application Support/Local`, `sites.json`,
`lightning-services` and `run`; and to reach the site's MySQL socket
under `run/<site id>/mysql/`. Opening those is the user's settings: a
session does not work around a sandbox that stops the runner, and
tells the user what was refused.

**A later version** is installed by the same steps again (the copy
overwrites). Whether an installed copy is the master's: `cmp` each
file against the repository's. If an upgrade of macOS should empty
`/usr/local`, the tool is installed again.

**Removing it**: `sudo rm -r /usr/local/lib/wp-local` and
`sudo rm /usr/local/bin/wp-local`.

## The check: after an install, and after Local or WP-CLI was updated

Do this once after `wp-local` is installed on a machine, and before
the next run for work whenever Local or the WP-CLI inside it was
updated. The runner finds PHP, the database clients and WP-CLI inside
Local's folders and has WP-CLI load the guard; an update can move
those or change how the guard takes effect, and a run without the
guard looks like any other.

With a site running in Local (one site is enough: the guard is loaded
the same way for every site):

1. With `/usr/local/lib/wp-local` as the working directory
   (`eval-file` takes a file under the working directory alone):
   `wp-local <site> eval-file wp-local-selftest.php`. A caller whose
   own rules keep it from changing directory copies
   `/usr/local/lib/wp-local/wp-local-selftest.php` into a folder
   under its working directory, runs `eval-file` on the copy from
   there, and deletes the copy: the guard that is tested is the
   installed one either way, since the runner loads the guard beside
   itself. The output has to show all five:
   - `http block on`
   - `cron spawn off`
   - `wp_mail    wp-local-guard.php`
   - `external   blocked (…)` — the selftest asks WordPress for
     `https://example.com/` once, to see the block hold
   - `siteurl` with a local address — the site's domain as Local
     shows it, not the host of the live site: the block lets the
     site's own host through, so a production address there would
     be reachable.

   If one differs (`OFF`, `ON`, another file name, `NOT BLOCKED`, a
   production address), stop here: do not run `wp-local` for work,
   and tell the user what the selftest printed.
2. From a directory the caller can write in: `wp-local <site> db
   tables`, then `wp-local <site> db export <file> --tables=<one
   table of that list>`. The first shows that the database answers;
   the second, that Local's `mysqldump` is found and runs. Delete the
   file afterwards unless the user wants it.

Then tell the user what each step showed.
