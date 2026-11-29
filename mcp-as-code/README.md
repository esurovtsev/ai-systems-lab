# MCP-as-Code Experiment

This experiment is based on the main idea from [Why LLM Agents Break on Real Data](https://grabduck.substack.com/p/why-llm-agents-break-on-real-data). LLM agents can struggle with large real-world datasets when the model context is used both for reasoning and for carrying the data. A better approach is to process large amounts of data outside the model and give the LLM only the smaller results it needs.

To study this problem, we test different ways for an agent to access and process the same data. This helps us see where the data is processed, how much of it enters the model context, and whether the full task is completed correctly. The goal is to compare different system designs, not the intelligence of the model.

## Videos

1. [Why AI Agents Break on Real Data](https://youtu.be/vlkxTIUxruY) — See what happens when an agent receives large tool responses through standard MCP.
2. [Fixing AI Agents on Real Data with Code Mode](https://youtu.be/y8QUqnwXVzo) — See how OpenCode processes MCP data in code and sends a smaller result to the model.
3. [MCP as Code: A Better Way for AI Agents to Process Real Data](https://youtu.be/aIStzjK6HUI) — See how an agent uses Python to process and save MCP data outside the model context.

## The Experiment

The experiment gives the agent a task based on a large public dataset. The agent must fetch the full dataset through MCP, one page at a time, select useful data, filter records by clear rules, make calculations, and save a structured result. The full prompt is available in [benchmark-prompt.txt](./benchmark-prompt.txt).

## Approaches We Compare

We run the same task in three different setups:

1. **Classical MCP** uses the original MCP flow. The model calls MCP tools directly and receives their results in its context.
2. **OpenCode Code Mode** uses the Code Mode feature in OpenCode. It allows the agent to call MCP tools from code and process the results before returning them to the model.
3. **MCP-as-Code** uses our own tool created to solve the same problem. It gives the agent a generated Python API for working with MCP data outside the model context.

This comparison shows how each approach handles the same task and the same data.

## Running the Experiments

Before you start, install OpenCode, Python 3, and the GitHub CLI, then sign in with `gh auth login`.

Each approach has its own folder:

- classical-mcp/
- opencode-code-mode/
- mcp-as-code-skill/

The MCP-as-Code approach uses a Python virtual environment that is not stored in Git. Before its first run, create the environment and install its dependencies:

```bash
cd mcp-as-code-skill
python3 -m venv .opencode/mcp-as-code/.venv
.opencode/mcp-as-code/.venv/bin/python3 -m pip install -r .opencode/mcp-as-code/requirements.txt
```

The steps are the same in every folder:

1. Run `./run.sh` to prepare the experiment and open OpenCode.
2. Paste the full prompt from [benchmark-prompt.txt](./benchmark-prompt.txt) into OpenCode and run it.
3. Wait until the task is complete, then close OpenCode.
4. Run `./analyze.sh` to check the result and save the measurements.

Run each experiment several times. A single run may be faster or slower by chance. After the runs, return to this main `mcp-as-code` directory and use `./stats.sh` to compare all analyzed runs. It lists only approaches that have results, so you can compare two approaches before running the third. For a fair comparison, use the same model, prompt, and number of runs in all approaches.

## Results

`./analyze.sh` saves every run in the `benchmark-results/` folder. It stores a safe OpenCode session export and a smaller summary file with the measurements.

From the main `mcp-as-code` directory, run `./stats.sh`. The report shows five columns: **Mode**, **Runs**, **Valid results**, **Final context**, and **Typical time**. A result counts as valid if its JSON file has the expected structure. Final context and typical time include failed runs.

## How Measurements Work

The main context measurement is **Final input context**. It is taken from the last completed model response and includes normal input tokens and cached input tokens:

    final input context = input + cache read + cache write

The analyzer also measures duration, tool calls, tool-output size, session export size, output and reasoning tokens, record count, and whether the result file is valid. Duration may include idle time if an OpenCode session is paused and continued later. The LLM provider may also respond faster or slower depending on its current load. For these reasons, duration gives a general idea of speed, not a precise performance measure.
