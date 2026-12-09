# Security policy

## Reporting a vulnerability

Please report security problems privately through GitHub: open the **Security** tab of this repository and choose
**Report a vulnerability**. Do not open a public issue for something exploitable.

## Scope

`arsynth` is an offline data generator. It reads no untrusted input during generation. Two things are worth reporting:

- **Pickle loading.** `arsynth/build.py` writes and resumes from checkpoint files with `pickle`. Only resume a build from a directory you created.
- **Secrets.** API keys for the optional LLM tools in `tools/` are read from environment variables only. If you find a
  place where a key could be written to disk, logged or committed, report it.

## Keys and this repository

No credentials belong in this repository. If you find one, report it as above so it can be revoked and removed from history.
