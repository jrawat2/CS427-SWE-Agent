"""Basic, safe local tools: read_file and write_file.

Both tools are synchronous and return a dict matching the environment
execute result shape: {"output": str, "returncode": int}.

Safety considerations (kept simple on purpose for a starter set):
- Paths are resolved to absolute paths.
- write_file creates parent directories as needed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
import shlex
from typing import Any

from . import register


RANGE_REGEX = re.compile(r'(\d+)(?:-(\d+))?')


@dataclass
class ReadFile:
    name: str = "read_file"
    description: str = "Read a UTF-8 text file."
    parameters: dict[str, Any] = field(
        default_factory=lambda: {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to the file to read"},
                "ranges": {"type": "list[string]", "description": "Line ranges in the file to read. For example: [\"1\", \"4-5\"]."},
            },
            "required": ["path"],
            "additionalProperties": False,
        }
    )

    def __call__(self, args: dict[str, Any], env: Any = None) -> dict[str, Any]:
        path_arg = str(args.get("path", ""))
        ranges_arg = list(args.get("ranges", []))

        try:
            parsed_ranges = self.parse_ranges(ranges_arg)
        except Exception as e:  # pragma: no cover - generic safety net
            return {"output": f"Invalid 'ranges': {e}", "returncode": 1}

        # If an environment is provided, run inside it so reads happen in the sandbox (e.g., /testbed)
        if env is not None:
            if not path_arg:
                return {"output": "Missing 'path'", "returncode": 2}
            if parsed_ranges:
                sed_range_args = [f'-e {range}p' if isinstance(range, int) else f'-e {range[0]},{range[1]}p' for range in parsed_ranges]
                cmd = f"sed -n {' '.join(sed_range_args)} -- {shlex.quote(path_arg)}"
            else:
                cmd = f"cat -- {shlex.quote(path_arg)}"
            return env.execute(cmd)
        # Fallback: host filesystem read
        try:
            p = Path(path_arg).expanduser().resolve()
            content = p.read_text(encoding="utf-8", errors="replace")
            if parsed_ranges:
                lines = content.splitlines()
                filtered_lines: list[str] = []
                for range in parsed_ranges:
                    if isinstance(range, int):
                        filtered_lines.append(lines[range - 1])
                    else:
                        if not (1 <= range[0] <= len(lines) and range[0] <= range[1] <= len(lines)):
                            raise IndexError
                        filtered_lines.extend(lines[range[0] - 1:range[1]])
                content = '\n'.join(filtered_lines)
            return {"output": content, "returncode": 0}
        except FileNotFoundError:
            return {"output": f"File not found: {path_arg}", "returncode": 2}
        except IsADirectoryError:
            return {"output": f"Is a directory: {path_arg}", "returncode": 21}
        except PermissionError:
            return {"output": f"Permission denied: {path_arg}", "returncode": 13}
        except IndexError:
            return {"output": f"Invalid 'ranges': A range is out of bounds for file line length", "returncode": 1}
        except Exception as e:  # pragma: no cover - generic safety net
            return {"output": f"Error reading file: {e}", "returncode": 1}
    
    @staticmethod
    def parse_ranges(ranges_arg: list[str]):
        parsed_ranges: list[int | tuple[int, int]] = []
        for range in ranges_arg:
            match = RANGE_REGEX.fullmatch(str(range))
            if not match:
                raise Exception(f'Invalid range {range}')
            if not match.group(2):
                parsed_ranges.append(int(match.group(1)))
            else:
                parsed_ranges.append((int(match.group(1)), int(match.group(2))))
        return parsed_ranges
        

@dataclass
class WriteFile:
    name: str = "write_file"
    description: str = "Write to a UTF-8 text file. If the file already exists, it is overwritten. Parent directories are created as needed."
    parameters: dict[str, Any] = field(
        default_factory=lambda: {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to the file to write to"},
                "content": {"type": "string", "description": "Content to write to the file"},
            },
            "required": ["path", "content"],
            "additionalProperties": False,
        }
    )

    def __call__(self, args: dict[str, Any], env: Any = None) -> dict[str, Any]:
        path_arg = str(args.get("path", ""))
        content_arg = str(args.get("content", ""))
        # If an environment is provided, run inside it so reads happen in the sandbox (e.g., /testbed)
        if env is not None:
            if not path_arg:
                return {"output": "Missing 'path'", "returncode": 2}
            if not content_arg:
                return {"output": "Missing 'content'", "returncode": 2}
            cmd = f"echo {shlex.quote(content_arg)} > {shlex.quote(path_arg)}"
            return env.execute(cmd)
        # Fallback: host filesystem read
        try:
            p = Path(path_arg).expanduser().resolve()
            p.parent.mkdir(parents=True, exist_ok=True)
            chars_written = p.write_text(content_arg, encoding="utf-8", errors="replace")
            if chars_written != len(content_arg):
                raise Exception(f'{chars_written} characters written instead of {len(content_arg)}')
            return {"output": content_arg, "returncode": 0}
        except IsADirectoryError:
            return {"output": f"Is a directory: {path_arg}", "returncode": 21}
        except PermissionError:
            return {"output": f"Permission denied: {path_arg}", "returncode": 13}
        except Exception as e:  # pragma: no cover - generic safety net
            return {"output": f"Error writing file: {e}", "returncode": 1}

@dataclass
class SearchFileContent:
    name: str = "search_file_content"
    description: str = (
        "Search for a keyword or regex pattern in a text file and show its surrounding context."
    )
    parameters: dict[str, Any] = field(
        default_factory=lambda: {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file to search",
                },
                "pattern": {
                    "type": "string",
                    "description": "Keyword or regex pattern to search for",
                },
                "context": {
                    "type": "integer",
                    "description": "Number of surrounding lines of context to show",
                    "default": 2,
                },
            },
            "required": ["path", "pattern"],
            "additionalProperties": False,
        }
    )

    def __call__(self, args: dict[str, Any], env: Any = None) -> dict[str, Any]:
        path_arg = str(args.get("path", ""))
        pattern = str(args.get("pattern", ""))
        context = int(args.get("context", 2))

        try:
            p = Path(path_arg).expanduser().resolve()
            if not p.exists():
                return {"output": f"File not found: {path_arg}", "returncode": 2}

            text = p.read_text(encoding="utf-8", errors="ignore")
            lines = text.splitlines()

            regex = re.compile(pattern)
            results = []

            for i, line in enumerate(lines):
                if regex.search(line):
                    start = max(0, i - context)
                    end = min(len(lines), i + context + 1)
                    snippet = "\n".join(
                        f"{j+1}: {lines[j]}" for j in range(start, end)
                    )
                    results.append(f"--- Match at line {i+1} ---\n{snippet}\n")

            if not results:
                return {"output": f"No matches for pattern '{pattern}'.", "returncode": 0}

            return {
                "output": "\n".join(results[:10]),  # show only first 10 matches for readability
                "returncode": 0,
            }

        except Exception as e:
            return {"output": f"Error searching file: {e}", "returncode": 1}

@dataclass
class ReplaceText:
    name: str = "replace_text"
    description: str = (
        "Search and replace text in a UTF-8 file."
    )

    parameters: dict[str, Any] = field(
        default_factory=lambda: {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file to modify.",
                },
                "old": {
                    "type": "string",
                    "description": "Text to search for.",
                },
                "new": {
                    "type": "string",
                    "description": "Text to replace it with.",
                },
            },
            "required": ["path", "old", "new"],
            "additionalProperties": False,
        }
    )

    def __call__(self, args: dict[str, Any], env: Any = None) -> dict[str, Any]:
        # Extract tool arguments
        path_arg = str(args.get("path", ""))
        old = str(args.get("old", ""))
        new = str(args.get("new", ""))

        # Basic validation
        if not path_arg:
            return {"output": "Missing 'path'", "returncode": 2}

        if old == "":
            # Empty search pattern
            return {
                "output": "Empty 'old' pattern is not allowed for replace_text.",
                "returncode": 1,
            }

        try:
            # Resolve file path safely
            p = Path(path_arg).expanduser().resolve()

            # Standard error cases
            if not p.exists():
                return {"output": f"File not found: {path_arg}", "returncode": 2}
            if p.is_dir():
                return {"output": f"Is a directory: {path_arg}", "returncode": 21}

            # Read file as UTF-8
            content = p.read_text(encoding="utf-8", errors="replace")

            # Count occurrences
            occurrences = content.count(old)
            if occurrences == 0:
                return {
                    "output": f"No occurrences of the given text were found in {path_arg}.",
                    "returncode": 0,
                }

            # Replace all matches
            new_content = content.replace(old, new)
            replaced = occurrences

            # Write updated file back to disk
            p.write_text(new_content, encoding="utf-8")

            return {
                "output": f"Replaced {replaced} occurrence(s) in {path_arg}.",
                "returncode": 0,
            }

        # Standard error codes
        except FileNotFoundError:
            return {"output": f"File not found: {path_arg}", "returncode": 2}
        except IsADirectoryError:
            return {"output": f"Is a directory: {path_arg}", "returncode": 21}
        except PermissionError:
            return {"output": f"Permission denied: {path_arg}", "returncode": 13}
        except Exception as e:
            return {"output": f"Error replacing text: {e}", "returncode": 1}

# Register defaults on import for convenience
register(ReadFile())
register(WriteFile())
register(SearchFileContent())
register(ReplaceText())
