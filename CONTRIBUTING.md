# Contributing

Thanks for considering contributing! A few guidelines to keep contributions consistent:

- Keep changes small and focused; open a PR per feature/bugfix.
- Follow existing code style and docstring conventions (short module docstrings and concise `#` inline comments).
- Add tests where practical and update the README if behavior changes.
- Run a quick lint and formatting pass before submitting (tools not enforced in this repo):

```powershell
python -m pip install flake8 black
black .
flake8 .
```

- For security-sensitive changes (Discord tokens, credentials), do not commit secrets. Use environment variables instead.

If you're unsure about a change, open an issue first describing the intent and we can iterate together.