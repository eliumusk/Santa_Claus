"""Minimal Santa Claus state kernel.

This package does not implement an autonomous agent. It gives a main agent
such as Claude Code a small, durable protocol for recording scientific actions.
"""

from santa_core.actions import ACTION_TYPES
from santa_core.action_tree import ActionTree
from santa_core.workspace import SantaWorkspace

__all__ = ["ACTION_TYPES", "ActionTree", "SantaWorkspace"]

