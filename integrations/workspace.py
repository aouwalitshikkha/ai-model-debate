from pathlib import Path


class LocalToolError(Exception):
    pass


class LocalWorkspace:
    """Safe file tools confined to one user-selected directory."""

    def __init__(self, root):
        self.root = Path(root).expanduser().resolve()
        if not self.root.is_dir():
            raise LocalToolError("Workspace directory does not exist.")

    def _resolve(self, value):
        if not value or not str(value).strip():
            raise LocalToolError("Path is required.")
        candidate = Path(str(value).strip()).expanduser()
        if not candidate.is_absolute():
            candidate = self.root / candidate
        resolved = candidate.resolve()
        try:
            resolved.relative_to(self.root)
        except ValueError:
            raise LocalToolError("Path must stay inside the configured workspace directory.") from None
        return resolved

    def list_directory(self, arguments):
        target = self._resolve(arguments.get("path") or ".")
        if not target.is_dir():
            raise LocalToolError("Not a directory.")
        entries = []
        for index, child in enumerate(sorted(target.iterdir(), key=lambda item: (not item.is_dir(), item.name.lower()))):
            if index >= 200:
                entries.append("... (truncated)")
                break
            kind = "dir" if child.is_dir() else "file"
            try:
                size = child.stat().st_size if child.is_file() else 0
            except OSError:
                size = 0
            entries.append(f"{kind} {child.name} ({size} bytes)" if kind == "file" else f"{kind} {child.name}/")
        relative = "." if target == self.root else str(target.relative_to(self.root))
        return f"Directory: {relative}\n" + ("\n".join(entries) if entries else "(empty)")

    def read_file(self, arguments):
        target = self._resolve(arguments.get("path"))
        if not target.is_file():
            raise LocalToolError("File does not exist.")
        if target.stat().st_size > 500_000:
            raise LocalToolError("File is larger than the 500 KB read limit.")
        try:
            return target.read_text(encoding="utf-8", errors="replace")[:200_000]
        except OSError as exc:
            raise LocalToolError(f"Could not read file: {exc}") from exc

    def write_file(self, arguments):
        target = self._resolve(arguments.get("path"))
        content = arguments.get("content")
        if not isinstance(content, str):
            raise LocalToolError("content must be a string.")
        if len(content) > 500_000:
            raise LocalToolError("Content is larger than the 500 KB write limit.")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        except OSError as exc:
            raise LocalToolError(f"Could not write file: {exc}") from exc
        return f"Wrote {len(content)} characters to {target.relative_to(self.root)}"

    def create_directory(self, arguments):
        target = self._resolve(arguments.get("path"))
        try:
            target.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise LocalToolError(f"Could not create directory: {exc}") from exc
        return f"Directory ready: {target.relative_to(self.root)}"

    def call(self, name, arguments):
        arguments = arguments if isinstance(arguments, dict) else {}
        handlers = {
            "filesystem__list_directory": self.list_directory,
            "filesystem__read_file": self.read_file,
            "filesystem__write_file": self.write_file,
            "filesystem__create_directory": self.create_directory,
        }
        handler = handlers.get(name)
        if not handler:
            raise LocalToolError(f"Unknown filesystem tool: {name}")
        return handler(arguments)

    def openai_tools(self):
        schema = lambda props, required: {"type": "object", "properties": props, "required": required}
        return [
            {
                "type": "function",
                "function": {
                    "name": "filesystem__list_directory",
                    "description": "List files and folders inside the configured workspace directory.",
                    "parameters": schema({"path": {"type": "string", "description": "Relative path (default '.')"}}, []),
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "filesystem__read_file",
                    "description": "Read a text file inside the configured workspace directory.",
                    "parameters": schema({"path": {"type": "string", "description": "Relative file path"}}, ["path"]),
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "filesystem__write_file",
                    "description": "Create or overwrite a file inside the configured workspace directory. Parent folders are created automatically.",
                    "parameters": schema({
                        "path": {"type": "string", "description": "Relative file path"},
                        "content": {"type": "string", "description": "Full file contents"},
                    }, ["path", "content"]),
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "filesystem__create_directory",
                    "description": "Create a folder inside the configured workspace directory.",
                    "parameters": schema({"path": {"type": "string", "description": "Relative folder path"}}, ["path"]),
                },
            },
        ]
