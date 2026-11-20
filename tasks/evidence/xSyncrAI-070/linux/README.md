# xSyncrAI-070 — Linux verification (credential-free, offline)

Run on November 19, 2026 (UTC start and finish in `started.txt` and `finished.txt`) against the implementation frozen at `2fd469aa0ca9e06e090d2a16ef9b64418714774c`.

- **Host:** macOS, Docker Desktop, server 29.9.3 `linux/arm64`. The daemon was not running at first; it was started locally, with no configuration change.
- **No provider calls** were made, and no real credential was read or used.
  - Every key was a `canary-…` value. Commands ran under `env -i`.
  - No root `.env` exists in the worktree.
  - Every container that could reach a provider code path ran with `--network none`.
  - No canary value appears in any recorded output (counted: 0 in every `.stdout`, `.stderr`, `.log` and `.jsonl`).
- Local paths in `wrapper-boundary.jsonl` are replaced by `<worktree>` and `<home>`. `SHA256SUMS` covers the scripts and the main outputs after that replacement.

## 1. Image rebuild

Built through the real wrapper (`--build --provider scripted`) from the current tree. No image existed beforehand.

```sh
env -i PATH=/usr/local/bin:/usr/bin:/bin HOME=$HOME ANTHROPIC_API_KEY=canary-… OPENAI_API_KEY=canary-… \
  agentic-workflow/.venv/bin/python agentic-workflow/tools/extraction_linux.py --build --provider scripted \
  < agentic-workflow/examples/extraction/classic-request.json
```

- **Image:** `xsyncrai-extraction-046:local` = `sha256:2dfe19e88603fb4840de0a7cae8705878fc6a1c483032ed194bc7ac062733bb1`, `linux/arm64`, user `app` (uid 10001).
- **Installed in the image:** anthropic 2.10.0, openai 2.54.0, httpx2 2.16.0, httpx 0.28.1, pydantic 2.14.1; Python 3.13.18 (`image.txt`).
- **Result:** exit 0, and one completed `extraction-v1` result on stdout (`wrapper-build-scripted.*`).

## 2. Parser isolation, resource limits and cleanup

These are main's existing probes, run unchanged with the documented hardened flags:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m --cap-drop ALL \
  --security-opt no-new-privileges --mount type=bind,src=$PWD/agentic-workflow/{src,examples,tests},dst=/app/…,readonly \
  xsyncrai-extraction-046:local python -m tests.<area>.linux_probe
```

| Probe | Exit | Result |
| --- | --- | --- |
| `tests.extraction.linux_probe` | 0 | 3 PDFs parsed in isolation. Timeout and cancellation children reaped; 256 KiB output cap, 512 MiB memory cap and file-size limit enforced; filesystem, network and fork denied; parser environment scrubbed to `LANG` and `PYTHONDONTWRITEBYTECODE` |
| `tests.matching.linux_probe` | 0 | 3 documents replayed (18 / 18 / 46 fields), 0 matching calls, tampering rejected |
| `tests.reconciliation.linux_probe` | 0 | 3 documents (14 / 14 / 43 checks), 0 provider calls, tampering rejected |
| `tests.explanation.linux_probe` | 0 | 3 documents (14 / 14 / 43 checks), 0 provider calls, tampering rejected |

## 3. In-container Anthropic SDK mock (`anthropic_linux_probe.py`)

Same hardened flags, `--network none`, with the probe mounted read-only and three variables forwarded by name: a canary `ANTHROPIC_API_KEY`, a canary `OPENAI_API_KEY` and `SYNCRAI_EXTRACTION_MODEL=claude-opus-5-5`.

```sh
docker run --rm --network none … --mount type=bind,src=$PWD/tasks/evidence/xSyncrAI-070/linux/anthropic_linux_probe.py,dst=/probe/anthropic_linux_probe.py,readonly \
  --env ANTHROPIC_API_KEY --env OPENAI_API_KEY --env SYNCRAI_EXTRACTION_MODEL xsyncrai-extraction-046:local python /probe/anthropic_linux_probe.py
```

The probe uses the image's installed SDK over an `httpx2` mock transport. Only the transport is injected, so the client is built with the adapter's own arguments. Settings come from `AnthropicExtractionSettings.load()`, and PDFs are parsed by the real isolated parser child. Result: exit 0, empty stderr (`probe-anthropic-sdk-mock.stdout`).

1. **Network disabled first.** DNS for the provider host fails, and so does a TCP connect to TEST-NET-1 (192.0.2.1). The probe aborts before any unmocked step if either succeeds.
2. **Wire request, for all three documents.**
   - Exactly one request per document: POST to `https://api.anthropic.com/v1/messages`, with body keys `model`, `max_tokens`, `system`, `messages` and `output_config`.
   - Main's exact prompt and region payload; `output_config` carries the provider schema and effort `low`.
   - No `anthropic-beta` header and no PDF bytes.
   - Exactly one header carries the key. SDK 2.10.0 sends it as `Authorization: Bearer <key>` (its `_api_key_auth`); no `x-api-key` header is sent. The OpenAI canary is absent.
3. **Parity with the scripted span path.** Fields, citations and blockers are identical. Methods are all `anthropic`, and the single attempt and record are `completed` with requested = returned = `claude-opus-5-5`.
4. **047/048 replay in Linux.** Each result replays through matching and reconciliation with the isolated parser. Changing the attempt provider to `openai` is rejected.
5. **Retry.** A 529 is followed by a success: 2 requests, then `[(server, server), (completed, completed)]`, and the result replays.
6. **Unmocked client.** The real SDK transport cannot leave the container: `provider_unavailable`, with 2 `connection` attempts and 2 `connection` records.
7. **Cleanup and canaries.** All 23 parser children (extraction plus replays) exited with the scrubbed environment. No canary appears in any result, matching or reconciliation output, failure, or the report.

## 4. Wrapper → container credential boundary (`wrapper_boundary.py`)

The **unmodified** `tools/extraction_linux.py` `main()` ran under `env -i`, with canary `ANTHROPIC_API_KEY` and `OPENAI_API_KEY`. An observer around `subprocess.run` recorded the argv and environment handed to Docker. The real Docker CLI and daemon then ran that argv with two documented changes:

- `--network none` inserted after `docker run`;
- for `--dump` runs, the image command replaced by a dump of the container's environment names.

This is not a Docker mock; every container really started. Results are in `wrapper-boundary.jsonl`.

| Wrapper arguments | Forwarded by name | Container environment | Real worker |
| --- | --- | --- | --- |
| `--provider scripted` | none | no `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` | exit 0, completed result |
| `--provider normalized` | none | no `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` | exit 0, completed result |
| `--provider anthropic --model claude-opus-5-5` | `ANTHROPIC_API_KEY`, `SYNCRAI_EXTRACTION_{MODEL,INPUT_TOKENS,OUTPUT_TOKENS}` | `ANTHROPIC_API_KEY` = canary; no `OPENAI_API_KEY` | exit 1, sanitized `extraction_failed` / `provider_unavailable`, 2 `connection` attempts, no stdout |
| `--provider openai --model gpt-6-luna` (dump only) | `OPENAI_API_KEY` + the same three settings | `OPENAI_API_KEY` = canary; no `ANTHROPIC_API_KEY` | not run |
| `--provider anthropic --model gpt-6-luna` | as for Anthropic | — | exit 1, sanitized `{"error":{"code":"extraction_failed"}}`, no request possible |
| `--provider anthropic`, no `ANTHROPIC_API_KEY` | — | — | wrapper exit 2 before Docker is invoked |

The argv never contains a key value, and the docker CLI receives keys only through its own environment. Container output contains no canary, except in the deliberate `--dump` checks, where values are replaced by `<canary:NAME>`.

**Observation (not a defect).** With an unsupported model, the wrapper forwards the key and starts the container, and the worker refuses at adapter construction. This is the same path OpenAI takes, and it matches main's documented CLI contract: "processing/config failure returns status 1 with sanitized stderr". The refusal code is the generic `extraction_failed`, not a distinct configuration code.

## What this does not establish

- Provider acceptance of the request, the schema, or the `Authorization: Bearer` credential form.
- Model quality, latency or usage, and the accuracy of the input estimate.
- Behavior on `linux/amd64`; only `linux/arm64` was run.

## Addendum — combined tree (merge with main `1cc7c14`, tested at `0bf9a1b`)

The image inputs (`src`, `pyproject.toml`, `poetry.lock`, the Dockerfile, `application.py`, the README) are unchanged since `2fd469a`, so the same image `sha256:2dfe19e8…` was reused. The four Linux probes and `anthropic_linux_probe.py` were rerun with the same flags: all exit 0, with no canary in the output ([`combined-tree-rerun.txt`](combined-tree-rerun.txt)). The rebuild and wrapper-boundary results above are from `2fd469a`.
