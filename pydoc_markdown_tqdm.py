import re
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from subprocess import check_output

from pydoc_markdown.contrib.processors.pydocmd import PydocmdProcessor
from pydoc_markdown.interfaces import SourceLinker

sub = partial(re.sub, flags=re.M)


@dataclass
class TqdmSourceLinker(SourceLinker):
    repo: str
    root: str

    def init(self, context):
        # The docs checkout has its own HEAD. The library lives one directory up.
        self.source_dir = (Path(context.directory) / self.root).resolve()
        self.sha = check_output(["git", "rev-parse", "HEAD"], cwd=self.source_dir, text=True).strip()

    def get_source_url(self, obj):
        if not obj.location or not obj.location.filename:
            return None
        try:
            path = Path(obj.location.filename).resolve().relative_to(self.source_dir)
        except ValueError:
            return None
        return f"https://github.com/{self.repo}/blob/{self.sha}/{path.as_posix()}#L{obj.location.lineno}"


class TqdmProcessor(PydocmdProcessor):
    def _process(self, node):
        if not getattr(node, "docstring", None):
            return

        # join long lines ending in escape (\)
        c = sub(r"\\\n\s*", "", node.docstring.content)
        # escape literal `*`
        c = sub(r"^(\w+\s{2,}:.*?)\*(.*?)$", r"\1\\*\2", c)
        # convert parameter lists to markdown list
        c = sub(r"^(\w+)\s{2,}(:.*?)$", r"* __\1__*\2*  ", c)
        # convert #issues to links
        c = sub(r"#(\d+)\b", r"[##\1](https://github.com/tqdm/tqdm/issues/\1)", c)
        # leave hex colours alone
        c = sub(r"#([0-9a-fA-F]{6})\b", r"##\1", c)
        # convert REPL code blocks to code
        c = sub(r"^(>>>|\.\.\.)(.*?)$", r"```\n\1\2\n```", c)
        c = sub(r"^(>>>|\.\.\.)(.*?)\n```\n```\n(>>>|\.\.\.)", r"\1\2\n\3", c)
        c = sub(r"^(>>>|\.\.\.)(.*?)\n```\n```\n(>>>|\.\.\.)", r"\1\2\n\3", c)
        c = sub(r"^(```)(\n>>>)", r"\1python\2", c)
        # hide <h2> from `nav`
        node.docstring.content = sub(r"^(.+?)\n[-]{4,}$", r"__\1__\n", c)

        return super()._process(node)
