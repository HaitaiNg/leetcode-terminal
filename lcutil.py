"""Local stand-ins for what LeetCode's Python environment provides.

Solutions import this with `from lcutil import *` inside a try block, so the
same file still works when pasted into LeetCode.
"""
from typing import *  # noqa: F401,F403
from collections import *  # noqa: F401,F403
from heapq import *  # noqa: F401,F403
from bisect import *  # noqa: F401,F403
from itertools import *  # noqa: F401,F403
from functools import cache, cmp_to_key, lru_cache, reduce  # noqa: F401
import math  # noqa: F401
import string  # noqa: F401
import re  # noqa: F401
import random  # noqa: F401
from collections import deque as _deque


class ListNode:
    def __init__(self, val=0, next=None):
        self.val = val
        self.next = next

    @staticmethod
    def from_list(values):
        head = None
        for v in reversed(values or []):
            head = ListNode(v, head)
        return head

    def to_list(self):
        out, node = [], self
        while node:
            out.append(node.val)
            node = node.next
        return out

    def __repr__(self):
        return f"ListNode({self.to_list()})"


class TreeNode:
    def __init__(self, val=0, left=None, right=None):
        self.val = val
        self.left = left
        self.right = right

    @staticmethod
    def from_list(values):
        """Build a tree from LeetCode's level-order format, e.g. [1,null,2,3]."""
        if not values or values[0] is None:
            return None
        root = TreeNode(values[0])
        queue, i = _deque([root]), 1
        while queue and i < len(values):
            node = queue.popleft()
            if i < len(values) and values[i] is not None:
                node.left = TreeNode(values[i])
                queue.append(node.left)
            i += 1
            if i < len(values) and values[i] is not None:
                node.right = TreeNode(values[i])
                queue.append(node.right)
            i += 1
        return root

    def to_list(self):
        out, queue = [], _deque([self])
        while queue:
            node = queue.popleft()
            if node is None:
                out.append(None)
                continue
            out.append(node.val)
            queue.append(node.left)
            queue.append(node.right)
        while out and out[-1] is None:
            out.pop()
        return out

    def __repr__(self):
        return f"TreeNode({self.to_list()})"
