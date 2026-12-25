# Connect OpenAI to AgentBench Lab

## Install

In Terminal, open this project directory and run

```bash
python -m pip install -r requirements.txt
```

Create an API key at https://platform.openai.com/api-keys and check API billing at https://platform.openai.com/settings/organization/billing. API usage is billed separately from ChatGPT.

On macOS with zsh, enter the key privately in the same terminal that will launch the dashboard

```zsh
read -s "OPENAI_API_KEY?OpenAI API key: "
echo
export OPENAI_API_KEY
python -m streamlit run app/dashboard.py
```

Do not paste the key into the dashboard, source code, or chat. It is read from the process environment and is not written to experiment logs.

## Run a real experiment

In the sidebar, enter an OpenAI model ID available to your API project. The second ID is optional. Using the same model compares two prompts. Using different models changes both model and prompt, so differences cannot be attributed to the prompt alone.

Select tasks and repetitions, choose a per-request output token budget, check the cost authorization and press **Run paid experiment**. Each selected task makes two requests per repetition. The full public Penguins CSV is included in each request, so input tokens can be substantial. A request may incur charges even if it times out. No automatic SDK retries are enabled.

Real results appear in the experiment selector and are labeled non-synthetic. Input/output tokens come from API usage. Cost is unknown and shown as unavailable because no price table is configured. Human-rubric tasks still require human evaluation. Model parameters must be supported by the selected model.

## Terminal alternative

```zsh
PYTHONPATH=. python scripts/run_openai.py --model-a YOUR_MODEL_ID --tasks PENG-001 --confirm-cost
```

Replace YOUR_MODEL_ID with a model ID available to your project. Optional flags include `--model-b`, `--repetitions` and `--max-tokens`. Logs are written as `real_run_*.jsonl`. To export a report, use `python scripts/report.py LOG_FILENAME` with `PYTHONPATH=.` before the command.

## Limitations

Live requests require a valid key, API access, billing and network connectivity. Real runs are not automatically replayed. Outputs can vary across calls. The runner records exception types for failures; check model access, billing and token budgets if requests fail. Existing mock logs may not be replayable after source changes. This version does not implement other providers, FastAPI or PostgreSQL.
