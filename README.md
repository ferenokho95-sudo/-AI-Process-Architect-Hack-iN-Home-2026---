# AI Process Architect

Основная версия для сдачи: Windows-приложение из архива
`AI-Process-Architect-Windows.zip`. Его исходники и готовый EXE находятся в `windows/`.
Файлы перенесены из архива без изменений, включая сборку приложения.

## Запуск Windows-версии

Запустите `run.cmd` в корне проекта или откройте
`windows/dist/Cards/AI Process Architect.exe`.
Python, браузер, интернет и ключи API для готового EXE не нужны.

Если запускаете исходники, нужен Python 3.11+ x64:

```powershell
python -m venv .venv-windows
.venv-windows/Scripts/python.exe -m pip install -r windows/requirements-dev.txt
$env:QT_QPA_PLATFORM_PLUGIN_PATH = (Resolve-Path '.venv-windows/Lib/site-packages/PySide6/plugins/platforms').Path
.venv-windows/Scripts/python.exe windows/app.py
```

Сборка EXE: `windows/build.ps1`. Подробная инструкция исходного пакета:
[windows/README.md](windows/README.md).
Явный путь к плагинам Qt нужен при запуске исходников из нашей папки:
в её названии есть запятая, из-за которой Qt неверно определяет свой префикс.
Готовый EXE проверен отдельно и запускается без этого параметра.

## Как показать результат

1. Откройте пример P001 или свой JSON. Выберите этап на схеме.
2. Откройте вкладку «Рекомендации» и нажмите «Проанализировать процесс».
3. Нажмите «Подставить рекомендацию». Это заполняет редактор, но ещё не меняет KPI.
4. Проверьте параметры, контроль человека и обоснование. Нажмите «Применить к To-Be».
5. Сравните As-Is и To-Be. Объём и ставка применяются к обеим моделям.
6. Сохраните сценарий в JSON. Его можно открыть снова.

Для контрольного расчёта откройте
`windows/examples/P001-control-scenario.json`: цикл 313 → 248 минут,
433,33 часа и 520 000 ₽ валовой экономии в месяц до расходов.
Это заданный сценарий, а не автоматически полученный прогноз.

## Проверки и версии

```powershell
$env:QT_QPA_PLATFORM_PLUGIN_PATH = (Resolve-Path '.venv-windows/Lib/site-packages/PySide6/plugins/platforms').Path
.venv-windows/Scripts/python.exe -m pytest windows/tests -q
```

Состав пакета и контрольные суммы записаны в
[отчёте сравнения](docs/VERSION_COMPARISON.md) и
[машинном манифесте](docs/windows-package-manifest.json).
Отчёт отдельно отмечает различия между локальным форматом Windows-версии
и официальными схемами организаторов.

Предыдущая Streamlit-версия сохранена. Её инструкция:
[README-WEB.md](README-WEB.md), запуск: `run-web.ps1`.
Корневые `requirements.txt` и `tests/` относятся к ней. Смешивать два окружения не нужно.

## Материалы защиты

- [Архитектура Windows-версии](docs/ARCHITECTURE.md)
- [Презентация HTML](docs/presentation.html)
- [Презентация PDF](docs/presentation-defense.pdf)
- [Речь на шесть минут](docs/SPEECH_6_MIN.md)
- [Как записать и отправить скринкаст](docs/SCREENCAST.md)
- [Порядок защиты](docs/DEFENSE.md)

Состав команды: Каневская Елизавета и Ершов Илья, МГТУ СТАНКИН,
ИДБ-24-12, 3 курс. Данные предоставлены пользователем.
Учебный проект использует синтетические данные и не подключается к системам банка.
История коммитов сохраняет указание на помощь Codex.
