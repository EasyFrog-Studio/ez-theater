# Dispatch real workers, then replay them

When the user asks for work to be done and replayed, you lead the session and choose each worker's model. Follow a model the user specifies; otherwise send your own kind of workers with your own tool for sub agents. They appear in the replay by themselves. Build it from the same session once they have finished.

In Codex that is all. The rest is for Claude Code, which can also send OpenAI workers.

An OpenAI worker needs the user's yes: the task and every file it reads go to OpenAI, and it can change files in the current folder. When the user has not asked for one but it would fit the work better, say so and wait for the answer. Then write only the delegated task and the necessary context to a temporary UTF-8 file, and run this in the user's project folder, in the background since a turn can take many minutes:

```bash
python "<skill>/scripts/office.py" <session id or path> --delegate gpt-6.2-sol < <task file>
```

Choose another supported model with `--delegate` when the work calls for it. The local Codex CLI must be logged in and have access to the model; a ChatGPT login does not cover the older ones. Codex refuses a folder that is neither a Git repository nor trusted by it: tell the user, and let them choose the folder. The answer Codex gives returns to you for review. A failed turn exits with an error and its reason; a turn that is cut off leaves no trace in the replay. Review the workspace before retrying work that may have written files. The replay shows one action per Codex turn and includes reported tokens. The prompt and answer stay out of the HTML.
