# Tasks until Monday 2026-11-23

One file per person.

I suggest you just make a copy of development as in a branch and to not continue working on your own old one as you will have some trouble merging etc. Easier to make a new one based on development. 

Start every task like this:

```
git fetch --all --prune
git checkout development
git pull
uv sync
git checkout -b feat/<name>-<task>
```

Do not merge into old branches. When done: `git push -u origin feat/<name>-<task>` and a pull request into `development`.

Big picture if you like to see: `docs/pipeline/pipeline_explained.md`.
