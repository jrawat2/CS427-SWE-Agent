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
        "Useful for understanding relationships between different modules."
    )
    parameters: dict = field(default_factory=lambda: {
        "type": "object",
        "properties": {
            "file_paths": {
                "type": "array",
                "items": {
                    "type": "string"
                },
                "description": "A list of file paths to read (e.g., ['src/main.py', 'src/utils.py'])."
            },
            "line_numbers": {
                "type": "boolean",
                "description": "If true, adds line numbers to the output (default: false). Useful for referencing specific lines later."
            }
        },
        "required": ["file_paths"],
        "additionalProperties": False,
    })

    def _read_file(self, file_path: str, use_line_numbers: bool) -> str:
        """Helper to safely read and format a single file."""
        path = Path(file_path).expanduser().resolve()
        
        if not path.exists():
            return f"Error: File '{file_path}' does not exist."
        if not path.is_file():
            return f"Error: '{file_path}' is not a file."

        try:
            with open(path, 'r', encoding='utf-8') as f:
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

        output_parts = []
        errors_occurred = False

        for file_path in file_paths:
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

        # Truncate if output is excessively large (safety mechanism for agents)
        # 100,000 chars is roughly 25k tokens, generous but safe for Gemini-Flash
        MAX_CHARS = 100000 
        if len(final_output) > MAX_CHARS:
            final_output = final_output[:MAX_CHARS] + "\n\n... [Output truncated due to length] ..."

        return {
            "output": final_output,
            "returncode": 1 if errors_occurred else 0
        }

# Auto-register the tool
register(ReadManyFilesTool())