# inimerge

`inimerge` is a small command line tool for merging layered INI files. I wrote it to handle the kind of config stack where a base file lives in the repo and a local file overrides a few keys.

The merge is intentionally simple: later files win, section and key order follow the first file that introduced them, and the output is plain INI.

## What it does

- reads one or more INI files from left to right
- overlays keys from later files on top of earlier ones
- keeps the first-seen order for sections and keys
- writes the merged file to `--out`, or prints it when `--out` is omitted
- reports how many keys were overridden when `--verbose` is set
- supports a `--check` flag that parses and merges without writing

## Edge cases

- keys before the first section raise an error with a line number
- duplicate keys inside one file: the last value wins
- comments starting with `#` or `;` are ignored
- section and key names are case-sensitive
- inline comments and continuation lines are not supported yet

## Usage

```sh
PYTHONPATH=src python -m inimerge base.ini local.ini --out merged.ini
```

Sample local override:

```ini
[server]
port = 9000
```

## Tests

```sh
PYTHONPATH=src python -m unittest discover -s tests
```

I kept the parser small on purpose. If a config needs includes or value interpolation, it should probably be handled by a different tool.
