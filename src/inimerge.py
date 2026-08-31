'''Layered INI merger with a small dataclass model.'''

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Sequence


class IniMergeError(ValueError):
    '''Raised when an INI file cannot be parsed or merged.'''


@dataclass(frozen=True)
class Option:
    '''One section key pair.'''

    section: str
    key: str
    value: str


@dataclass
class IniDocument:
    '''In-memory INI document that keeps first-seen ordering.'''

    source: str
    sections: dict[str, dict[str, str]] = field(default_factory=dict)
    section_order: list[str] = field(default_factory=list)

    def set_option(self, section: str, key: str, value: str) -> None:
        if section not in self.sections:
            self.sections[section] = {}
            self.section_order.append(section)
        self.sections[section][key] = value

    def get_option(self, section: str, key: str) -> str | None:
        return self.sections.get(section, {}).get(key)

    def iter_options(self) -> Iterable[Option]:
        for section in self.section_order:
            for key, value in self.sections[section].items():
                yield Option(section, key, value)


@dataclass
class MergeResult:
    '''Merged document plus basic information about the operation.'''

    document: IniDocument
    sources: list[str]
    overrides: list[Option] = field(default_factory=list)


def parse_ini(text: str, source: str = '<string>') -> IniDocument:
    '''Parse a small INI dialect into an IniDocument.'''

    document = IniDocument(source=source)
    current_section: str | None = None
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith('#') or line.startswith(';'):
            continue
        if line.startswith('[') and line.endswith(']'):
            section = line[1:-1].strip()
            if not section:
                raise IniMergeError(f'{source}:{line_number}: empty section name')
            current_section = section
            if section not in document.sections:
                document.sections[section] = {}
                document.section_order.append(section)
            continue
        if '=' not in line:
            raise IniMergeError(f'{source}:{line_number}: expected key = value')
        if current_section is None:
            raise IniMergeError(f'{source}:{line_number}: key outside a section')
        key, value = line.split('=', 1)
        key = key.strip()
        value = value.strip()
        if not key:
            raise IniMergeError(f'{source}:{line_number}: empty key')
        document.set_option(current_section, key, value)
    return document


def load_document(path: Path) -> IniDocument:
    '''Read and parse one file from disk.'''

    try:
        text = path.read_text(encoding='utf-8')
    except OSError as exc:
        raise IniMergeError(f'{path}: {exc}') from exc
    return parse_ini(text, source=str(path))


def merge_documents(documents: Sequence[IniDocument]) -> MergeResult:
    '''Overlay documents left to right so later files win.'''

    if not documents:
        raise IniMergeError('at least one input file is required')
    merged = IniDocument(source='<merged>')
    overrides: list[Option] = []
    for document in documents:
        for option in document.iter_options():
            previous = merged.get_option(option.section, option.key)
            if previous is not None:
                overrides.append(option)
            merged.set_option(option.section, option.key, option.value)
    return MergeResult(merged, [document.source for document in documents], overrides)


def render_document(document: IniDocument) -> str:
    '''Render a document back to plain INI text.'''

    blocks: list[str] = []
    for section in document.section_order:
        lines = [f'[{section}]']
        for key, value in document.sections[section].items():
            lines.append(f'{key} = {value}')
        blocks.append(chr(10).join(lines))
    if not blocks:
        return ''
    return (chr(10) * 2).join(blocks) + chr(10)


def build_parser() -> argparse.ArgumentParser:
    '''Create the command line parser.'''

    parser = argparse.ArgumentParser(prog='inimerge', description='Merge layered INI files.')
    parser.add_argument('inputs', nargs='+', type=Path, help='INI files from base to local')
    parser.add_argument('--out', type=Path, help='write merged output here instead of stdout')
    parser.add_argument('--check', action='store_true', help='parse and merge without writing')
    parser.add_argument('--verbose', action='store_true', help='print override details to stderr')
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    '''Run the CLI and return a process exit code.'''

    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        documents = [load_document(path) for path in args.inputs]
        result = merge_documents(documents)
    except IniMergeError as exc:
        parser.exit(2, f'inimerge: {exc}' + chr(10))
    if args.verbose:
        for option in result.overrides:
            print(f'override [{option.section}] {option.key} = {option.value}', file=sys.stderr)
    if args.check:
        print(f'checked {len(result.sources)} files, {len(result.overrides)} overrides')
        return 0
    output = render_document(result.document)
    if args.out is None:
        sys.stdout.write(output)
    else:
        args.out.write_text(output, encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
