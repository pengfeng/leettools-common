# Process to update the locale files

The translation runtime stays in `src/leettools/common/i18n`, but the repo-local
catalog files now live under `src/leettools/i18n/locales`.

Run the maintenance scripts from `src/leettools/common/i18n`.

1. First extract all the strings from the codebase.
```bash
./reset_i18n.sh
```

2. If you only want to inspect untranslated entries, use:
```bash
bash ./check_i18n.sh
```

3. Compile the `.po` files after editing translations.

```bash
pybabel compile -d ../../i18n/locales
```

4. Run the unit tests to ensure the translations are working.

Get to the project root, run the following command to run the unit tests.
```bash
cd ../../../..
conda run -n llmeds pytest -s tests/leettools/common/test_i18n.py
```

Add the updated translation files to git if updated.
