# Install BuntingFold

BuntingFold is a single Python file plus a pytest suite. There is no server, no
database, no service, and no account to create.

## Prerequisites

| Requirement | Notes |
| --- | --- |
| Python 3.10 or newer | `python3 --version`. 3.11 is what it is developed against. |
| pip | `python3 -m pip --version`. Comes with CPython. |
| A terminal | Any width; all report output fits 80 columns. |

Nothing else. **System packages are never installed by this project and no
`sudo` is needed.** The only Python package installed is the pinned test runner
(`pytest==9.1.1` in `requirements.txt`); the tool itself is standard library
only.

## Package manager

**pip** (`requirements.txt` + `pyproject.toml`). Do not mix in conda/poetry.

## Steps

1. **Install dependencies and the `buntingfold` command.**

   ```bash
   bash install.sh
   ```

   This upgrades pip/setuptools/wheel when the machine is online, installs the
   pinned test runner from `requirements.txt`, installs the project in editable
   mode so the `buntingfold` console script lands on your PATH, prints an import
   self-check, and then **exits**. It does not start anything and is safe to run
   again.

   If you would rather not install anything at all, skip this step: the tool
   runs straight from the file with `python3 buntingfold.py ...`.

2. **Run the demo (non-interactive, exits 0).**

   ```bash
   bash demo.sh
   ```

   Exercises all three calculators in imperial and metric plus two deliberate
   input failures, so you can see the full output contract in one pass.

3. **Run the tool.**

   ```bash
   python3 buntingfold.py --help
   python3 buntingfold.py length --span 12ft --flag-width 8in --gap 4in --end-allowance 6in
   ```

   If step 1 installed the console script, `buntingfold --help` works too.
   `python3 -m buntingfold --help` is equivalent.

4. **Run the tests.**

   ```bash
   python3 -m pytest
   ```

   Behavioural tests covering measurement parsing, all three calculators,
   the CLI wiring, the JSON output, and the validation/exit-code contract.

## Uninstall

Nothing is left running. `python3 -m pip uninstall buntingfold` removes the
console script; delete the directory to remove everything else.
