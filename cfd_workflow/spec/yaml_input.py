"""Load ordinary YAML values and catch repeated keys in a study file."""

from collections.abc import Hashable

import yaml
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode

_MERGE_TAG = "tag:yaml.org,2002:merge"
_VALUE_TAG = "tag:yaml.org,2002:value"


class StudyLoader(yaml.SafeLoader):
    """Report duplicate keys while retaining PyYAML's safe constructors and aliases."""

    def __init__(self, stream: str) -> None:
        super().__init__(stream)
        self._checked: set[MappingNode] = set()

    def flatten_mapping(self, node: MappingNode) -> None:
        # Inspect explicit entries before PyYAML merges mappings. An explicit
        # override of an inherited value is valid. A repeated key in the same
        # mapping could silently replace a CAD input or an entire mesh recipe.
        if node not in self._checked:
            self._checked.add(node)
            keys: set[Hashable] = set()
            merge_key = object()
            for key_node, _ in node.value:
                if key_node.tag == _MERGE_TAG:
                    key = merge_key
                elif key_node.tag == _VALUE_TAG:
                    key = key_node.value
                else:
                    key = self.construct_object(key_node)
                if not isinstance(key, Hashable):
                    raise ConstructorError(
                        None, None, "found an unhashable key", key_node.start_mark
                    )
                if key in keys:
                    raise ConstructorError(
                        "while reading a study mapping",
                        node.start_mark,
                        f"found duplicate key {key_node.value!r}",
                        key_node.start_mark,
                    )
                keys.add(key)
        super().flatten_mapping(node)
