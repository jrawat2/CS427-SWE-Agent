from dataclasses import dataclass, field
from typing import Any
from pathlib import Path
import json
from datetime import datetime

from minisweagent.tools import register


@dataclass
class TodoWriteTool:
    name: str = "todo_write"
    description: str = (
        "Maintain and update a TODO list to track tasks and progress. "
        "Use this to add tasks, mark tasks as complete, or update the list. "
        "The TODO list persists across agent steps."
    )
    parameters: dict = field(default_factory=lambda: {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["add", "complete", "view", "clear"],
                "description": "Action to perform: add (new task), complete (mark task done), view (show all tasks), clear (reset list)"
            },
            "task": {
                "type": "string",
                "description": "Task description (required for 'add' action, optional for 'complete' to match task)"
            },
            "task_id": {
                "type": "integer",
                "description": "Task ID to mark complete (alternative to matching by task text)"
            }
        },
        "required": ["action"],
        "additionalProperties": False,
    })
    
    todo_file: Path = field(default_factory=lambda: Path.home() / ".minisweagent_todo.json")
    
    def _load_todos(self) -> list[dict]:
        """Load existing TODO list from file."""
        if not self.todo_file.exists():
            return []
        try:
            with open(self.todo_file, 'r') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return []
    
    def _save_todos(self, todos: list[dict]) -> None:
        """Save TODO list to file."""
        try:
            with open(self.todo_file, 'w') as f:
                json.dump(todos, f, indent=2)
        except IOError as e:
            raise RuntimeError(f"Failed to save TODO list: {e}")
    
    def _format_todos(self, todos: list[dict]) -> str:
        """Format TODO list for display."""
        if not todos:
            return "TODO list is empty."
        
        lines = ["TODO List:", "=" * 50]
        for i, todo in enumerate(todos, 1):
            status = "✓" if todo.get("completed", False) else " "
            task = todo.get("task", "")
            timestamp = todo.get("created", "")
            lines.append(f"{i}. [{status}] {task}")
            if timestamp:
                lines.append(f"   Created: {timestamp}")
        
        completed = sum(1 for t in todos if t.get("completed", False))
        total = len(todos)
        lines.append("=" * 50)
        lines.append(f"Progress: {completed}/{total} tasks completed")
        
        return "\n".join(lines)
    
    def __call__(self, args: dict, env: Any | None = None) -> dict:
        """Execute TODO list operation."""
        action = args.get("action")
        
        if not action:
            return {
                "output": "Error: 'action' parameter is required",
                "returncode": 1
            }
        
        try:
            todos = self._load_todos()
            
            if action == "add":
                task = args.get("task")
                if not task:
                    return {
                        "output": "Error: 'task' parameter required for 'add' action",
                        "returncode": 1
                    }
                
                new_todo = {
                    "task": task,
                    "completed": False,
                    "created": datetime.now().isoformat()
                }
                todos.append(new_todo)
                self._save_todos(todos)
                
                return {
                    "output": f"Added task #{len(todos)}: {task}\n\n{self._format_todos(todos)}",
                    "returncode": 0
                }
            
            elif action == "complete":
                task_id = args.get("task_id")
                task_text = args.get("task")
                
                if task_id is not None:
                    # Complete by ID
                    if 1 <= task_id <= len(todos):
                        todos[task_id - 1]["completed"] = True
                        todos[task_id - 1]["completed_at"] = datetime.now().isoformat()
                        self._save_todos(todos)
                        return {
                            "output": f"Marked task #{task_id} as complete\n\n{self._format_todos(todos)}",
                            "returncode": 0
                        }
                    else:
                        return {
                            "output": f"Error: Invalid task_id {task_id}. Valid range: 1-{len(todos)}",
                            "returncode": 1
                        }
                
                elif task_text:
                    # Complete by matching text
                    for todo in todos:
                        if task_text.lower() in todo["task"].lower() and not todo.get("completed", False):
                            todo["completed"] = True
                            todo["completed_at"] = datetime.now().isoformat()
                            self._save_todos(todos)
                            return {
                                "output": f"Marked task as complete: {todo['task']}\n\n{self._format_todos(todos)}",
                                "returncode": 0
                            }
                    
                    return {
                        "output": f"Error: No incomplete task found matching '{task_text}'",
                        "returncode": 1
                    }
                
                else:
                    return {
                        "output": "Error: Either 'task_id' or 'task' required for 'complete' action",
                        "returncode": 1
                    }
            
            elif action == "view":
                return {
                    "output": self._format_todos(todos),
                    "returncode": 0
                }
            
            elif action == "clear":
                self._save_todos([])
                return {
                    "output": "TODO list cleared",
                    "returncode": 0
                }
            
            else:
                return {
                    "output": f"Error: Unknown action '{action}'. Valid actions: add, complete, view, clear",
                    "returncode": 1
                }
        
        except Exception as e:
            return {
                "output": f"Error: {str(e)}",
                "returncode": 1
            }


# Auto-register the tool
register(TodoWriteTool())
