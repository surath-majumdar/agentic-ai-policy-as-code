# Agentic AI policy as code

Three AI agents turn a written governance mandate into a tested Rego policy, **without any data
leaving your machine**.

- **The agents propose.** An Architect, a Developer and a QA agent work together on each policy.
- **OPA decides.** No AI model decides whether a policy passes its tests.
- **A person approves.** Nothing is enforced without a named reviewer and a change request.
- **[Portfolio and demo video](https://surath-majumdar.github.io/projects/agentic-ai-policy-as-code/)**

## Why it runs locally

Many companies hold back on agentic AI because prompts can carry internal rules, resource names and
architecture to an outside service. Here the model runs on the laptop through
[Ollama](https://ollama.com), and the swarm refuses to start if it cannot verify that.

An address like `localhost` is not proof. Ollama's cloud features are on by default, and a local request
can be passed on to a cloud model. These controls close that gap:

| Control | How it is enforced |
|---|---|
| Local address | Only this machine's own address is accepted |
| No cloud models | Ollama must report that cloud is off, before and after each run |
| Model on disk | The model must be stored locally. Its digest is recorded as evidence |
| No other connections | The swarm's Python process is blocked from reaching any other machine |
| No hosted option | The code has no hosted model provider, and LangSmith tracing is off |
| Generated Rego | Network functions are removed from OPA before it compiles a policy |

The result is written to `evidence.json` for every run, and a policy cannot be promoted without it.

**Prove it yourself:** turn off Wi-Fi and run the swarm.

### What this does not cover

- **Ollama itself** is a separate program that checks for its own updates. Block it with a firewall
  rule where that is not acceptable.
- **Your editor** may send code to a cloud service, for example through an AI assistant.
- **GitHub** receives whatever you push. `output/`, which holds the prompts, is ignored by git.

### When the internet is needed

| Step | Internet |
|---|---|
| Install the tools and download the model | Once |
| Run, test, replay and promote | No |
| Push to GitHub and run CI | Yes |

## How it works

```mermaid
flowchart TD
  M["Mandate, written by people"] --> A["Architect: exact rules"]
  A -->|"exact rules"| Q["QA: tests, without seeing a policy"]
  A -->|"exact rules"| D["Developer: Rego"]
  Q --> G{"OPA gates"}
  D --> G
  G -->|"does not compile, or an owner or automatic test fails"| D
  G -->|"owner or automatic test fails twice"| A
  G -->|"QA test fails"| T["QA: is the policy or the test wrong?"]
  T -->|"policy"| D
  T -->|"test"| G
  G -->|"planted bugs unnoticed"| S["QA: judges what exposes them"]
  S --> G
  G -->|"all pass"| H["Human review"]
  H --> P["policies/, enforced by CI"]
  G -->|"out of rounds"| X["Needs a person"]
```

| Agent | Job | Limits |
|---|---|---|
| **Architect** | Turns the mandate into exact rules, and corrects them if they contradict the owner's examples | May only use fields listed for the resource |
| **Developer** | Writes the Rego from the rules | Gets no template of the answer |
| **QA** | Writes tests from the rules and judges failures | May withdraw only its own tests, after judging the resource again without seeing the policy. Every withdrawal is reported |

The three agents are roles, not separate programs. For each turn, Python sends that agent's instructions
and material to Ollama, checks the reply and hands the work to the next step. LangGraph controls the order.
The agents can share one model or use different ones.

### The gates

1. **Compile.** `opa check --strict`, without network, clock or host functions.
2. **Tests** from three sources: the mandate owner's cases, automatic cases (a missing required field, also
   where an exception applies, text in a number field, and an unrelated resource) and QA's own cases. The agents cannot change the first two.
3. **Planted bugs.** Small errors are put into the policy, such as `!=` becoming `==`. The tests must catch
   at least 80% of them. Changes that alter no verdict are not counted. For the others, the program finds a
   resource that exposes the bug, and QA judges it without seeing the policy. This tests the tests.

## Set it up

You need Python 3.11 or later, OPA, Conftest and [Ollama](https://ollama.com/download).

```bash
brew install opa conftest
git clone https://github.com/surath-majumdar/agentic-ai-policy-as-code.git
cd agentic-ai-policy-as-code
python3.12 -m venv ~/.venvs/pac-swarm && source ~/.venvs/pac-swarm/bin/activate
pip install -e '.[dev]'
```

**Turn off Ollama's cloud** ([Ollama FAQ](https://docs.ollama.com/faq)):

- With the Ollama app: turn off Cloud in its settings.
- Without the app: add `"disable_ollama_cloud": true` to `~/.ollama/server.json`, then restart Ollama with
  `brew services restart ollama`, or stop `ollama serve` and start it again.

Then download a model that fits your memory:

| Memory | Model | Download |
|---|---|---|
| 32 GB or more | `qwen3-coder:30b` (default) | 19 GB |
| 24 GB | `gpt-oss:20b` | 14 GB |
| 8 GB | `qwen2.5-coder:7b` | 4.7 GB |

All three are free and open-weight, under the Apache 2.0 license. Smaller models make more mistakes.

```bash
ollama pull qwen3-coder:30b
pac-swarm check
```

`check` shows that the setup is local, or says what to fix:

```text
Local only
  Endpoint       http://127.0.0.1:11434 (this machine)
  Ollama cloud   off, version 0.40.25
  Model on disk  qwen3-coder:30b (19.0 GB)
  Network        connections to any other machine are blocked for this process
```

## Run it

```bash
# With the local model
pac-swarm run mandates/kafka-topic-partitions.yaml

# Without a model: the agents' answers are hand-written, OPA is real
pac-swarm run mandates/kafka-topic-partitions.yaml --replay tests/fixtures/partitions.jsonl
```

Use `--model gpt-oss:20b` for another model, or `--developer-model`, `--architect-model` and `--qa-model`
to choose one per agent.

Every run writes a folder in `output/`:

| File | Content |
|---|---|
| `report.md` | What happened, open assumptions and withdrawn tests. Start here |
| `policy.rego`, `policy_test.rego` | The policy and its tests |
| `evidence.json` | Test results, data boundary, model digest and file hashes |
| `transcript.jsonl` | Every prompt and answer. Can be replayed with `--replay` |

## Approve a policy

```bash
pac-swarm promote output/<run> --approved-by "Your Name" --change CHG-00015
```

This checks that nothing changed since the run, repeats the gates and copies the policy into `policies/`,
where CI enforces it. Replayed runs are refused. The change number is a stand-in for a real approval: only
its format is checked, and there is no ServiceNow connection.

## Mandates

| Mandate | Rule |
|---|---|
| `kafka-topic-partitions` | Exactly 6 partitions, unless there is an approved change request |
| `kafka-topic-durability` | At least 3 replicas and a safe `min.insync.replicas` |
| `cost-center-label` | Every Deployment has a valid cost center, for showback and chargeback |

To add one, copy a file in `mandates/`. It needs the statement, one compliant resource and a few cases that
must be blocked or allowed. Before promoting, add a resource that must be blocked as
`samples/noncompliant/<mandate id>.yaml`.

## Project layout

| Path | Content |
|---|---|
| `pac_swarm/graph.py`, `prompts.py` | The agents and the order they work in |
| `pac_swarm/gates.py` | OPA checks, tests and planted bugs |
| `pac_swarm/local_only.py` | The data boundary |
| `mandates/`, `samples/` | Input written by people |
| `policies/` | Approved policies |
| `tests/` | Run with `pytest` |

## Status and limits

- This is a proof of concept. The automated tests run real OPA with scripted agent answers, some of them
  recorded from real runs.
- Results with `qwen3-coder:30b` on a MacBook Pro (M5 Pro, 48 GB), December 2026: the first round over the
  three mandates gave 1 policy that passed all gates. After improving the feedback to the agents, 16 of 20 runs
  did, and 4 stopped as `needs_human`. The gates became stricter during these runs, and repeated runs give
  similar policies, so this is not a precise success rate.
- Passing the gates is not proof of correctness. Three gaps were found only by a separate review: an approved
  ticket excused a missing partition count, text was accepted in a number field, and an approved ticket excused
  text instead of a number. The last one had already been approved and was replaced. Every mandate now gets
  automatic tests for all three.
- Known gap in the approved partitions policy: with an approved ticket, `true`, `false` and a number written as
  text are allowed.
- One mandate covers one resource kind.
- A model may run out of rounds. The run then ends as `needs_human`, and nothing can be promoted.
- Passing the gates proves that a policy matches its tests. A person still has to confirm the Architect's
  assumptions.
