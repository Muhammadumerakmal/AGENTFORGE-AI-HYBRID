# Repository Guidelines

## Project Structure & Module Organization

This repository is currently empty. As code is introduced, keep application source, tests, and static assets in clearly named directories, and document their roles here. Group related modules together rather than placing unrelated files at the repository root. Keep generated output and local dependencies out of version control.

## Build, Test, and Development Commands

No build system, package manager, or development commands are configured yet. When adding tooling, document the exact commands for installing dependencies, running the application, checking formatting, and executing tests. Prefer repeatable commands defined in the project configuration over undocumented local steps.

## Coding Style & Naming Conventions

Follow the conventions of the language and frameworks introduced to the project. Use consistent indentation within each file, descriptive names, and focused modules. Add a formatter or linter when the first language-specific toolchain is established, and run it before submitting changes. Avoid unrelated formatting changes in functional patches.

## Testing Guidelines

No test framework or coverage target is currently defined. Add tests alongside new behavior, including relevant failure cases, and keep test names descriptive of the behavior under test. Document the test command and any coverage expectations when the test suite is introduced. Run the relevant checks before requesting review.

## Commit & Pull Request Guidelines

There is no Git history available from which to infer a commit convention. Write concise, imperative commit subjects that describe the change, such as `Add configuration validation`. Keep commits focused. Pull requests should explain the purpose and behavior of the change, link relevant issues when available, and describe the checks run. Include screenshots for visible interface changes.

## Security & Configuration

Do not commit credentials, tokens, or machine-specific configuration. Document required environment variables and provide a safe example configuration when configuration is added.