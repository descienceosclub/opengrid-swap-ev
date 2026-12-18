# 🤝 Contributing to OpenGrid-Swap

Thank you for building with **Descience Opensource Club (DOS Club)**! Follow this workflow so everyone can collaborate smoothly without duplicate work.

## 1. Claiming an Issue
* Browse the **Issues** tab and pick an unassigned issue (look for `good first issue` if you are just getting started).
* Comment **`I'd like to work on this!`** on the issue.
* A maintainer will assign the issue to you and add the `claimed` label. *(If there is no update or PR within 7 days, the issue may be reopened for other contributors.)*

## 2. Setting Up Your Branch
1. **Fork** this repository to your personal GitHub account.
2. Clone your fork locally and add the upstream remote:
   ```bash
   git remote add upstream https://github.com<dosclub-org>/opengrid-swap-ev.git
   ```
3. Create a descriptive branch from `main`:
   ```bash
   git checkout -b feat/issue-1-nh48-graph
   ```

## 3. Coding Standards
* Place your code in the matching module folder inside `src/` (`geospatial`, `simulation`, `optimization`, or `dashboard`).
* Add clear docstrings and type hints to functions.
* Do **not** commit large raw datasets (>25 MB) directly to Git; add sample CSV/GeoJSON files to `data/` and document download scripts in `docs/`.

## 4. Submitting a Pull Request (PR)
1. Push your branch to your fork and open a **Pull Request** against `main`.
2. In the PR description, include **`Closes #<issue-number>`** (e.g., `Closes #1`) so GitHub automatically links and closes the issue upon merge.
3. Include screenshots or terminal output showing your code running cleanly.
