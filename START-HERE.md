# ContractLens — portable source bundle

Compare two JSON OpenAPI contracts locally.

## English

Prerequisite: Python 3.10 or later. No runtime packages, credentials or network connection are required. Extract this ZIP into a normal folder, and open a terminal in the extracted folder containing `pyproject.toml`.

**Windows (PowerShell):**

```powershell
py -3 --version
py -3 -m contractlens examples/catalog-v1.json examples/catalog-v2.json --format html --fail-on never | Set-Content -Encoding utf8 report.html
py -3 -m unittest discover -s tests -v
```

If `py` is unavailable, substitute `python` (version 3.10+).

**Linux/macOS (Terminal):**

```sh
python3 --version
python3 -m contractlens examples/catalog-v1.json examples/catalog-v2.json --format html --fail-on never > report.html
python3 -m unittest discover -s tests -v
```

Open `report.html` in your browser. The included `examples/report.html` is also ready to open, with results generated from fictional inputs. The filters and search are offline. Replace the sample JSON paths with your own input paths to analyze your own files using the CLI; the standalone report is a viewer, not a browser-based analyzer. The normal CLI exit status is meaningful; the example uses `--fail-on never` to produce the demo without a compatibility gate.

Optional install when you have downloaded the separate wheel from the same release: use `python -m pip install --no-index --no-deps PATH_TO_WHEEL.whl` (or `py -3` / `python3` in place of `python`). Run `python -m contractlens --help` for the installed CLI. An install is not required for the portable source bundle.

Consult [README](README.md) for coverage, limitations and safety notes. [README (Russian)](README.ru.md) is available too.

## Русский

Нужен Python 3.10 или новее. Для запуска не требуются библиотеки, ключи или Интернет. Распакуй ZIP, открой терминал в папке, где лежит `pyproject.toml`, и выполни команды из разделов Windows/Linux выше. Если Windows не знает команду `py`, используй `python` версии 3.10+.

Открой `report.html` в браузере. В папке `examples` уже лежит готовый пример отчёта, а в `docs` настоящие скриншоты. Поиск и фильтры работают офлайн. Для анализа собственных файлов передай пути к своим JSON вместо демонстрационных; HTML сам по себе не запускает анализатор.

Отдельный wheel можно установить локально без сети командой `python -m pip install --no-index --no-deps PATH_TO_WHEEL.whl`. Для этого ZIP установка не обязательна. Подробности и ограничения — в [README на русском](README.ru.md).

MIT, см. [LICENSE](LICENSE).
