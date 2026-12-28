# How Git Stores Data

Git is a content-addressable file system with a version control interface built on top. Understanding its object model explains most of its behavior.

## Objects

Git stores four kinds of objects in the .git/objects directory. A blob holds the contents of a file, without its name. A tree lists file names, permissions and the blobs or subtrees they point to, representing one directory. A commit points to a top-level tree and records the author, committer, message and one or more parent commits. An annotated tag points to another object and adds a name, message and tagger. Every object is identified by the hash of its contents, historically SHA-1, so identical file contents are stored only once.

## References

A branch is simply a file under .git/refs/heads containing the hash of a commit. Creating a branch is therefore cheap: Git writes one small file. HEAD is a reference to the currently checked-out branch, or directly to a commit when in detached HEAD state.

## The index

The index, also called the staging area, is a binary file at .git/index that records which content will go into the next commit. Running git add copies the current file content into a blob and updates the index; git commit then builds tree objects from the index.

## Merging and rebasing

A merge creates a new commit with two parents, preserving the exact history of both branches. A rebase instead replays commits from one branch on top of another, creating new commits with new hashes and a linear history. Because rebasing rewrites commits, it should not be used on branches that other people have already pulled. The reflog records where references pointed in the past, so lost commits can usually be recovered with git reflog.
