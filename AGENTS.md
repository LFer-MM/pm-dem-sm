# Agent notes

## Where data and models live (this machine)

`data/` and `models/` are local only (both gitignored). On the lab PC they
are **symlinks to a 1 TB USB SSD** (Kingston XS1000, ext4, mounted at
`/mnt/pher` at boot and on plug-in via `/etc/fstab`):

- `data -> /mnt/pher/pm-dem-sm/data`, `models -> /mnt/pher/pm-dem-sm/models`
  in the main checkout. Every path in configs, docs and run manifests
  (`data/...`, `/home/pher/MCD/pm-dem-sm/data/...`) resolves through them.
- The package finds both relative to the code it runs from
  (`config.REPO_ROOT`). **A new worktree needs the same two links** before
  it runs anything, or its outputs land in fresh folders on the system disk:
  `ln -s /mnt/pher/pm-dem-sm/data data && ln -s /mnt/pher/pm-dem-sm/models models`
  (git ignores them: `/models` in `.gitignore`, `/data` in `.git/info/exclude`).
- Before a long run, check the drive is mounted and on the fast link:
  `findmnt /mnt/pher` and `lsusb -t` showing `Driver=uas, 10000M`. The only
  USB-C port is at the back and is sensitive to the plug (it once came up at
  480M and once dropped out). If the drive is missing, scripts fail with
  "no such file"; nothing is written to the system disk.
- Write generated configs and records with paths relative to the repository
  (see `pm_dem_sm.model.cases`), never the absolute path of a worktree.
- Details and history: `docs/data_provenance.md`, "Storage".

## Architecture diagrams (archify skill)

Architecture diagrams are made with the [archify](https://github.com/tt-a1i/archify)
skill. It is installed per machine, not vendored in this repo:

```bash
npx skills add tt-a1i/archify   # installs to ~/.agents/skills/archify
```

Agents that do not load `~/.agents/skills` automatically (e.g. Claude Code)
should read `~/.agents/skills/archify/SKILL.md` before authoring a diagram.

Conventions for this repo:

- Diagrams live at fixed paths in `docs/diagrams/`: the spec
  `<name>.architecture.json` and its rendered `<name>-architecture.html`.
  Edit the existing spec in place; do not use archify's default timestamped
  `.archify/` folders (they are gitignored).
- Render with `make diagrams` (override `NODE=` / `ARCHIFY=` if `node` or the
  skill live elsewhere).
- When a code change alters what a diagram shows, update its spec in the same
  change and set `meta.repository.revision` to the commit it describes.
