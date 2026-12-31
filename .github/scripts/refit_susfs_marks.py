#!/usr/bin/env python3
"""refit_susfs_marks.py <kernel_patches dir> <common kernel dir>

susfs4ksu 2026-12-31 ("sus_path: Always make sus paths visible to root allowed
apps") rewrote the first lines of susfs_is_inode_sus_path(), which
common/_susfs/marks.patch of kernel_patches replaces as a whole. Its hunk no
longer fits, and fix_susfs_runtime.py ends the build.

This gives that hunk the lines the new SUSFS has, and keeps the new check: once
in the function marks.patch puts there, once in the folder listing it adds, so
both give the same answer. Runs after SUSFS is in the tree, before postsusfs.

It retires itself: an older SUSFS, or a marks.patch that already knows the
check, is left alone. A shape it does not know is an error.
"""
import os
import re
import sys

PATCH = os.path.join(sys.argv[1], "common", "_susfs", "marks.patch")
SUSFS_C = os.path.join(sys.argv[2], "fs", "susfs.c")
CHECK = "current->seccomp.mode"

# the old hunk, and what it becomes: the new lines are context, so they stay
OLD = (
    "-\tif (uid < 10000) {\n"
    "+\tif (uid < 10000)\n"
    " \t\treturn false;\n"
    "-\t}\n"
    " \n"
)
NEW = (
    " \t// Make sure we target for user apps only.\n"
    " \tif (uid < 10000)\n"
    " \t\treturn false;\n"
    " \n"
    " \t// Make sure root allowed apps can always see the sus paths.\n"
    " \tif (!current->seccomp.mode)\n"
    " \t\treturn false;\n"
    " \n"
)
# the folder listing has no counterpart in SUSFS, so its check is an added line
OLD_DIR = "+\tif (uid < 10000 || !static_branch_unlikely(&susfs_has_marks))\n"
NEW_DIR = "+\tif (uid < 10000 || !current->seccomp.mode || !static_branch_unlikely(&susfs_has_marks))\n"


def die(m):
    sys.exit("::error::refit_susfs_marks: " + m)


def count(text, signs):
    return sum(1 for line in text.splitlines() if line[:1] in signs)


def read(p):
    with open(p, encoding="utf-8", errors="surrogateescape", newline="") as f:
        return f.read()


def main():
    if not os.path.exists(PATCH):
        print("marks.patch: not in this patches_ref")
        return
    if CHECK not in read(SUSFS_C):
        print("marks.patch: this SUSFS has no root check, nothing to refit")
        return
    s = read(PATCH)
    if CHECK in s:
        print("marks.patch: knows the root check already")
        return

    if s.count(OLD) != 1 or s.count(OLD_DIR) != 1:
        die("marks.patch has a new shape, check it against this SUSFS")
    at = s.index(OLD)
    if s.index(OLD_DIR) < at or "\n@@ " in s[at:s.index(OLD_DIR)]:
        die("the two places are no longer in one hunk of marks.patch")

    old_side = count(NEW, " -") - count(OLD, " -")
    new_side = count(NEW, " +") - count(OLD, " +")
    start = s.rindex("\n@@ ", 0, at) + 1
    end = s.index("\n", start)
    m = re.fullmatch(r"@@ -(\d+),(\d+) \+(\d+),(\d+) @@(.*)", s[start:end])
    if not m:
        die("cannot read the hunk header")
    header = "@@ -%s,%d +%s,%d @@%s" % (m[1], int(m[2]) + old_side, m[3], int(m[4]) + new_side, m[5])
    s = s[:start] + header + s[end:].replace(OLD, NEW).replace(OLD_DIR, NEW_DIR)

    with open(PATCH, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(s)
    print("marks.patch: refitted to the root check of this SUSFS")


main()
