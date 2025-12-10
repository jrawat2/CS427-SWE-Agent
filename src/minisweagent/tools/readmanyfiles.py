from dataclasses import dataclass, field
from typing import Any
from pathlib import Path

from minisweagent.tools import register

@dataclass
class ReadManyFilesTool:
    name: str = "read_many_files"
    description: str = (
        "Read the content of multiple files simultaneously. "
        "Returns a concatenated, succinct representation of the file contents. "
        "Useful for understanding relationships between different modules. "
        "Supports glob patterns (e.g., 'docs/*.md', '**/*.py') to match multiple files."
    )
    parameters: dict = field(default_factory=lambda: {
        "type": "object",
        "properties": {
            "file_paths": {
                "type": "array",
                "items": {
                    "type": "string"
                },
                "description": "A list of file paths or glob patterns to read (e.g., ['src/main.py', 'docs/*.md', '**/*.py'])."
            },
            "line_numbers": {
                "type": "boolean",
                "description": "If true, adds line numbers to the output (default: false). Useful for referencing specific lines later."
            }
        },
        "required": ["file_paths"],
        "additionalProperties": False,
    })

    def _resolve_glob_patterns(self, file_paths: list[str]) -> list[Path]:
        """Expand glob patterns to actual file paths."""
        resolved_files = []
        for pattern in file_paths:
            # Check if pattern contains glob characters
            if '*' in pattern or '?' in pattern or '[' in pattern:
                matches = sorted(Path.cwd().glob(pattern))
                resolved_files.extend([f for f in matches if f.is_file()])
            else: # Not a glob pattern, just resolve the path
                resolved_files.append(Path(pattern).expanduser().resolve())
        return resolved_files

    def _read_file(self, file_path: Path, use_line_numbers: bool) -> str:
        """Helper to safely read and format a single file."""
        if not file_path.exists():
            return f"Error: File '{file_path}' does not exist."
        if not file_path.is_file():
            return f"Error: '{file_path}' is not a file."

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            content = []
            if use_line_numbers:
                # Dynamic width for line numbers
                width = len(str(len(lines)))
                for i, line in enumerate(lines, 1):
                    content.append(f"{i:{width}d} | {line.rstrip()}")
            else:
                content = [line.rstrip() for line in lines]
            
            return "\n".join(content)
            
        except UnicodeDecodeError:
            return f"Error: File '{file_path}' appears to be binary and cannot be read as text."
        except Exception as e:
            return f"Error reading '{file_path}': {str(e)}"

    def __call__(self, args: dict, env: Any | None = None) -> dict:
        """Execute the multi-file read operation."""
        file_paths = args.get("file_paths", [])
        use_line_numbers = args.get("line_numbers", False)

        if not file_paths:
            return {
                "output": "Error: No 'file_paths' provided.",
                "returncode": 1
            }

        # Resolve glob patterns to actual file paths
        resolved_files = self._resolve_glob_patterns(file_paths)
        
        if not resolved_files:
            return {
                "output": "Error: No files matched the provided patterns.",
                "returncode": 1
            }

        output_parts = []
        errors_occurred = False

        for file_path in resolved_files:
            # Header for succinct visual separation
            output_parts.append(f"## File: {file_path}")
            output_parts.append("=" * 50)
            
            # Read content
            file_content = self._read_file(file_path, use_line_numbers)
            output_parts.append(file_content)
            
            if file_content.startswith("Error:"):
                errors_occurred = True
                
            output_parts.append("=" * 50)
            output_parts.append("")  # Single blank line between files

        final_output = "\n".join(output_parts)

        MAX_CHARS = 100000 
        if len(final_output) > MAX_CHARS:
            final_output = final_output[:MAX_CHARS] + "\n\n... [Output truncated due to length] ..."

        return {
            "output": final_output,
            "returncode": 1 if errors_occurred else 0
        }

# Register the tool
register(ReadManyFilesTool())