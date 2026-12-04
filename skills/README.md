# Agent Skills

This directory contains [Agent Skills](https://agentskills.io) for working with the PyEDS library.

The [pyeds skill](pyeds/SKILL.md) helps coding agents inspect, query, traverse and export Compound Discoverer
(`.cdResult`) and Proteome Discoverer (`.pdResult` / `.pdResultDetails`) results. It also covers HTML reports,
checking and tagging items, and writing Discoverer Scripting Node scripts.

## Installation

### Install PyEDS

Install the library into the Python environment used by your agent. Run this command from the repository root,
where `setup.py` is located:

```shell
python -m pip install .
```

The package named `pyeds` on PyPI is a different project, so install this library from its source.
See the [library requirements](../README.md#requirements) for dependencies and optional packages.

### Install the Skill

Copy the whole `skills/pyeds` folder, including its `SKILL.md`, `references` and `scripts`, to a skills directory
supported by your agent. Common destinations are:

| Agent | Project installation | Personal installation |
| --- | --- | --- |
| [GitHub Copilot](https://docs.github.com/en/copilot/concepts/customizations/agent-skills) | `.github/skills/pyeds` | `~/.copilot/skills/pyeds` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/pyeds` | `~/.claude/skills/pyeds` |

Project paths are relative to the project where you will use the skill; `~` denotes your home directory.
Each destination should contain `SKILL.md`, `references` and `scripts` directly. Check your agent's documentation
for the locations supported by the version and interface you use.

## Usage

Open your agent in the target project and ask it to use the skill. For example:

> Use the pyeds skill to inspect data.cdResult and list the available entities and properties.

> Use the pyeds skill to analyze data.cdResult and export all compounds with an mzCloud match to CSV, including their names and retention times.

> Use the pyeds skill to analyze data.cdResult and create a PDF report showing processing workflow schema, including table of all node parameters.

Provide the result file path and the output you need. Keep any companion `<file>View` file alongside the result
file so that checks and tags are available. For saving your edits, the skill describes the backup and update
workflow in [editing.md](pyeds/references/editing.md).

See [SKILL.md](pyeds/SKILL.md) for the main instructions and links to the detailed API references.

## Schema Inspector

The bundled inspector can also be run directly using the Python environment
where PyEDS is installed. Replace `<skill-dir>` with the absolute directory
containing the installed `SKILL.md`, and `<result-file>` with the absolute path
to your result file. These commands work from any current working directory:

```shell
python "<skill-dir>/scripts/inspection.py" "<result-file>"
python "<skill-dir>/scripts/inspection.py" "<result-file>" -e Compounds -s
```

The first command lists available entities and counts. The second shows the columns, their availability,
connections and three sample rows for `Compounds`. A column marked `Available=False` is defined in the schema
but cannot currently be selected or used for filtering.

The inspector reads the result without modifying it. Use `--help` to list its options, or see
[schema.md](pyeds/references/schema.md) for workflows, enum values, distribution maps and schema paths.
The complete skill includes its code examples and reference files; using them does not require the PyEDS source
checkout or access to GitHub. Result files are supplied separately.
