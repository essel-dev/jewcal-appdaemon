# Local Development

## Install

### Project code

```sh
cd
git clone # path-to-this-repository.git
cd # path-to-downloaded-repository
```

#### uv

Install [uv](https://docs.astral.sh/uv/).

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh

uv python install 3.13
uv sync --upgrade
pnpm update --interactive --latest --include-github-actions

```

#### Pre-commit

```sh
uvx pre-commit install
uvx pre-commit autoupdate
uvx pre-commit run --all-files
```

## Develop

### Config Appdaemon

Set up the AppDaemon add-on on Home Assistant OS:

```yaml
system_packages:
  - git
python_packages:
  - requests
init_commands:
  - chmod +x /homeassistant/appdaemon/init_commands.sh
  - /homeassistant/appdaemon/init_commands.sh
```

### Start AppDaemon

Toggle `input_boolean.development` to `on` in Hass.

```sh
uv run appdaemon -c appdaemon
# pkill -9 -f "appdaemon"
```

To test a local `jewcal` checkout (`~/jewcal`) before publishing to TestPyPI (so both the IDE and AppDaemon see live changes):

```sh
uv pip install -e ~/jewcal
uv run --no-sync appdaemon -c appdaemon
```

To test a pre-release `jewcal` from TestPyPI (using `pyproject.toml` dependencies, so the IDE also sees it):

```sh
uv sync \
  --prerelease=allow \
  --refresh-package jewcal \
  --upgrade-package jewcal \
  --index-url https://test.pypi.org/simple/ \
  --extra-index-url https://pypi.org/simple/ \
  --index-strategy unsafe-best-match

uv run --no-sync appdaemon -c appdaemon
```

Revert back to the production PyPI release when done:

```sh
uv sync --upgrade-package jewcal
```

Callbacks overview is available at http://127.0.0.1:5050/aui/index.html#/state?tab=callbacks

## Tests & Lint

Run all checks (format, lint, type-check, unit tests):

```sh
uvx --with tox-uv tox
```

### Testing Against a Local `jewcal` Checkout

Run unit tests against a local `jewcal` checkout (`~/jewcal`):

```sh
PYTHONPATH=~/jewcal/src uv run python -m unittest discover -s tests -v
```

### Testing a Branch in Home Assistant

To test a branch before merging to `main`, replace `main` with the branch name in `init_commands`:

```yaml
init_commands:
  - >-
    curl -fsSL https://raw.githubusercontent.com/essel-dev/jewcal-appdaemon/<branch>/jewcal_appdaemon.py
    -o /config/appdaemon/apps/jewcal_appdaemon.py.tmp
    && mv /config/appdaemon/apps/jewcal_appdaemon.py.tmp /config/appdaemon/apps/jewcal_appdaemon.py
    || true
```
